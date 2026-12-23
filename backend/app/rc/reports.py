from collections import Counter
from datetime import UTC, date, timedelta
from statistics import mean
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter
from sqlalchemy import select

from ..auth import DB, Actor, check
from ..db import DEMO, Analysis, Approval, Issue, Usage, Version, env, now
from ..jira_read import today
from ..requests import scoped
from .common import ratio, utc
from .exports import export
from .models import Case, Defect, Link, Plan, Repo
from .risk import risks
from .state import states as derive_states
from .trace import matrix, pct

router = APIRouter()
TITLES = {
    "executive": ("管理摘要", "Executive summary"),
    "weekly": ("每週進度", "Weekly report"),
    "risk": ("風險報告", "Risk report"),
    "delivery": ("交付報告", "Delivery report"),
    "uat": ("驗收報告", "UAT report"),
    "impact": ("變更影響", "Change impact"),
}


def hours(values):
    return round(mean(values) / 3600, 2) if values else None


def local_day(value):
    """資料庫時間為 UTC，期間與趨勢依工作區時區的日曆日計算，與週報一致。"""
    zone = ZoneInfo(env("JIRA_TIMEZONE", "Asia/Taipei"))
    return value.replace(tzinfo=UTC).astimezone(zone).date()


def report(s, m, start, end, project, customer, owner, kind, en):
    day = today()
    if kind == "weekly" and not start:
        start = (end or day) - timedelta(days=6)
    check(not start or not end or start <= end, "Invalid date range", 422)
    base = matrix(s, m)
    options = {k: sorted({x[k] for x in base}) for k in ("project", "customer", "owner")}
    matches = [
        x
        for x in base
        if all(
            not val or x[k] == val
            for k, val in (
                ("project", project),
                ("customer", customer),
                ("owner", owner),
            )
        )
    ]
    rows = [
        x
        for x in matches
        if (not start or local_day(x["changed"]) >= start)
        and (not end or local_day(x["changed"]) <= end)
    ]
    reqs = {x["rid"]: x for x in rows}
    versions = {x["vid"]: x for x in rows}
    current = list(reqs.values())
    gaps = {rid: set() for rid in reqs}
    for x in rows:
        gaps[x["rid"]].update(x["gaps"])
    n = len(reqs)
    coverage = pct(rows)
    status = derive_states(s, m, rows, day)
    risk = risks(s, m, rows, en, states=status)["items"]
    counts = Counter(x["severity"] for x in risk)
    health = ("Critical" if counts["High"] else "Watch" if counts["Medium"] else "Stable") if n else None
    overdue = [x for x in current if status[x["rid"]].late]
    jira = [x for x in current if x["jira"]]
    done = [x for x in jira if x["stage"] == "done"]
    late = [x for x in jira if status[x["rid"]].late]
    issues = {x.version_id: x for x in s.scalars(scoped(Issue, m).where(Issue.version_id.in_(versions)))}
    from ..db import Delivery

    updates = {
        x.issue_id: x.remote_updated_at
        for x in s.scalars(
            scoped(Delivery, m).where(Delivery.issue_id.in_([i.id for i in issues.values()]))
        )
    }
    cycle, lead = [], []
    for x in done:
        issue = issues[x["vid"]]
        completed = updates.get(issue.id)
        if completed and completed >= issue.created_at:
            cycle.append((completed - issue.created_at).total_seconds())
            lead.append((completed - x["created"]).total_seconds())
    links = {
        (x.repo_id, x.sha)
        for x in s.scalars(
            scoped(Link, m).where(Link.version_id.in_(versions), Link.state == "Confirmed")
        )
        if x.sha in versions[x.version_id]["commits"]
    }
    pr, build = [], []
    for repo in s.scalars(scoped(Repo, m).where(Repo.scope == "managed", Repo.enabled.is_(True))):
        for x in repo.data.get("pulls", []):
            if (repo.id, x["sha"]) in links and x["reviewed"]:
                pr.append((utc(x["reviewed"]) - utc(x["created"])).total_seconds())
        for run in repo.data.get("runs", []):
            if (repo.id, run["sha"]) in links:
                build.extend(
                    j["result"] == "success"
                    for j in run["jobs"]
                    if "build" in j["name"].lower() and j["result"] in ("failure", "success")
                )
    cases = (
        scoped(Case, m)
        .with_only_columns(Case.id)
        .where(
            Case.plan_id.in_(
                scoped(Plan, m).with_only_columns(Plan.id).where(Plan.version_id.in_(versions))
            )
        )
    )
    defects = s.scalars(scoped(Defect, m).where(Defect.case_id.in_(cases))).all()
    approvals = s.scalars(
        scoped(Approval, m).where(Approval.version_id.in_(versions), Approval.decision == "Approved")
    ).all()
    uses = s.execute(
        select(Usage, Analysis.provider)
        .join(Analysis)
        .where(
            Analysis.organization_id == m.organization_id,
            Usage.organization_id == m.organization_id,
            Analysis.requirement_id.in_(reqs),
        )
    ).all()
    billed = [u for u, provider in uses if provider == "OpenAI"]
    cost = None
    if (
        billed
        and all(u.input_tokens is not None and u.output_tokens is not None for u in billed)
        and env("AI_INPUT_USD_PER_MILLION")
        and env("AI_OUTPUT_USD_PER_MILLION")
    ):
        cost = round(
            sum(
                u.input_tokens * float(env("AI_INPUT_USD_PER_MILLION"))
                + u.output_tokens * float(env("AI_OUTPUT_USD_PER_MILLION"))
                for u in billed
            )
            / 1000000,
            6,
        )
    changed = set(
        s.scalars(
            scoped(Version, m)
            .with_only_columns(Version.requirement_id)
            .where(Version.action.in_(["edit", "revise"]), Version.requirement_id.in_(reqs))
        )
    )
    indicators = {
        "health": health,
        "requirements": n,
        "delivery": ratio(len(done), len(jira))["value"],
        "overdue": ratio(len(late), len(jira))["value"],
        "cycleHours": hours(cycle),
        "leadHours": hours(lead),
        "reviewHours": hours(pr),
        "build": ratio(sum(build), len(build))["value"],
        "coverage": coverage["acceptance"]["value"],
        "defects": sum(x.state != "Closed" for x in defects),
        "uat": coverage["uat"]["value"],
        "scopeChanges": ratio(len(changed), n)["value"],
        "high": counts["High"],
        "aiUsage": len(uses),
        "aiCost": cost,
        "aiAdoption": ratio(sum(not x.edited for x in approvals), len(approvals))["value"],
    }
    until = end or day
    span = min(366, max(1, (until - start).days + 1)) if start else 30
    dates = [until - timedelta(days=i) for i in reversed(range(span))]
    volume = Counter(local_day(x["changed"]) for x in current)
    defects_by_day = Counter(local_day(x.created_at) for x in defects)
    prev = Counter(local_day(x["changed"]) for x in {y["rid"]: y for y in matches}.values())
    trend = [
        {
            "date": d,
            "count": volume[d],
            "previous": prev[d - timedelta(days=span)],
            "defects": defects_by_day[d],
        }
        for d in dates
    ]
    riskids = {x["requirement_id"] for x in risk}
    drill = [
        {
            "id": x["rid"],
            "number": x["number"],
            "version": x["version"],
            "title": x["title"],
            "owner": x["owner"],
            "status": x["status"],
            "jira": x["jira"],
            "uat": x["uat"],
            "sit": x["sit"],
            "gaps": sorted(gaps[x["rid"]]),
            "commits": x["commits"],
            "releases": x["releases"],
            "changed": x["rid"] in changed,
            "late": status[x["rid"]].late,
            "accepted": status[x["rid"]].accepted,
        }
        for x in current
        if {
            "risk": x["rid"] in riskids,
            "delivery": bool(x["jira"]),
            "impact": x["rid"] in changed,
        }.get(kind, True)
    ]
    title = TITLES[kind][int(en)]
    details = {
        "risk": (
            f"High {counts['High']} · Medium {counts['Medium']}"
            if en
            else f"高風險 {counts['High']} · 中風險 {counts['Medium']}"
        ),
        "delivery": f"Jira Done {len(done)}/{len(jira)}" if en else f"Jira 完成 {len(done)}/{len(jira)}",
        "uat": f"UAT {coverage['uat']['numerator']}/{n}",
        "impact": f"{len(changed)} " + ("revised" if en else "筆已修改"),
        "weekly": str(start) + " – " + str(until),
        "executive": (
            health if en else {"Critical": "高風險", "Watch": "需關注", "Stable": "穩定"}.get(health)
        )
        or "N/A",
    }
    if jira:
        jira_text = (
            f"Overdue Jira issues {len(late)}/{len(jira)}"
            if en
            else f"Jira 工單逾期 {len(late)}/{len(jira)}"
        )
    else:
        jira_text = "No linked Jira issues" if en else "尚無關聯 Jira 工單"
    scope = f"{n} requirements" if en else f"{n} 筆需求"
    parts = [title, scope]
    if overdue:
        parts.append(f"Overdue {len(overdue)}" if en else f"逾期 {len(overdue)} 筆")
    parts.append(jira_text)
    if kind != "delivery" or jira:
        parts.append(details[kind])
    summary = " · ".join(parts)
    return {
        "title": title,
        "summary": summary,
        "indicators": indicators,
        "statuses": Counter(x["status"] for x in current),
        "risk": counts,
        "coverage": coverage,
        "trend": trend,
        "items": drill,
        "options": options,
        "generated": now(),
        "demo": (DEMO and m.demo) or any(x["demo"] for x in rows),
        "recommendations": list(dict.fromkeys(x["mitigation"] for x in risk))[:3],
    }


@router.get("/reports")
def executive(
    s: DB,
    m: Actor,
    start: date | None = None,
    end: date | None = None,
    project: str = "",
    customer: str = "",
    owner: str = "",
    kind: Literal["executive", "weekly", "risk", "delivery", "uat", "impact"] = "executive",
    en: bool = False,
    fmt: Literal["json", "xlsx"] = "json",
):
    result = report(s, m, start, end, project, customer, owner, kind, en)
    if fmt == "xlsx":
        rows = [
            ["SpecFlow", result["summary"]],
            list(result["indicators"]),
            [x if x is not None else "N/A" for x in result["indicators"].values()],
        ]
        for data in [result["items"], result["trend"]]:
            if data:
                rows.append(list(data[0]))
                rows.extend(list(x.values()) for x in data)
        return export(rows, fmt, "SpecFlow")
    return result
