"""每個 AC 一列，測試覆蓋與通過率分別按 AC 和去重案例計數。"""

import hashlib
from collections import defaultdict
from datetime import timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from sqlalchemy import func, select

from ..auth import DB, Actor, check
from ..db import (
    Approval,
    Criterion,
    Customer,
    Delivery,
    Functional,
    Issue,
    Org,
    Project,
    User,
    Version,
    env,
    now,
)
from ..db import Requirement as R
from ..requests import scoped
from .common import ratio, version
from .exports import export
from .models import (
    AcceptanceMark,
    Case,
    Decision,
    Defect,
    Execution,
    Link,
    Mapping,
    Plan,
    Release,
    Repo,
    Report,
    Scenario,
)
from .readiness import ci_evidence

router = APIRouter()
# 追溯缺口的顯示名稱（中文, 英文），供後端組成的說明文字使用。
GAPS = {
    "unlinked_jira": ("未建單", "No Jira issue"),
    "sync_error": ("Jira 同步待核對", "Jira sync needs review"),
    "jira_incomplete": ("Jira 尚未完成", "Jira not done"),
    "jira_stale": ("Jira 資料已過期", "Jira data outdated"),
    "missing_code": ("缺開發證據", "No code evidence"),
    "ci_failed": ("CI 失敗", "CI failed"),
    "ci_expired": ("CI 結果已過期", "CI result expired"),
    "ci_policy": ("尚未設定必要的 CI 流程", "Required CI workflows not set"),
    "ci_unverified": ("CI 尚待確認", "CI not verified"),
    "github_sync_error": ("GitHub 同步異常", "GitHub sync error"),
    "github_stale": ("GitHub 資料已過期", "GitHub data outdated"),
    "report_failed": ("報告失敗", "Test report failed"),
    "missing_criteria": ("缺驗收條件", "No acceptance criteria"),
    "missing_case": ("缺案例", "No test case"),
    "defect": ("缺陷未解", "Open defect"),
    "failed": ("測試失敗", "Failed tests"),
    "stale": ("證據過期", "Evidence outdated"),
    "incomplete": ("待執行", "Tests not run"),
    "revalidate": ("需重新驗證", "Needs revalidation"),
    "acceptance_pending": ("逐條驗收未完成", "Acceptance checks pending"),
    "sit": ("缺 SIT", "SIT pending"),
    "uat": ("待 UAT", "UAT pending"),
    "closed_without_evidence": ("已完成但缺證據", "Done without evidence"),
}


def gap_names(gaps, en=False):
    names = [GAPS.get(g, (g, g))[int(en)] for g in sorted(gaps)]
    return (", " if en else "、").join(names)


def index(items, key):
    result = defaultdict(list)
    for x in items:
        result[getattr(x, key)].append(x)
    return result


def pct(rows):
    req = {x["rid"] for x in rows}
    ac = [x for x in rows if x["ac_id"]]
    cases = {k: v for row in rows for k, v in row["results"].items()}
    runs = [x for x in cases.values() if x in ("Passed", "Failed")]
    return {
        "requirements": ratio(len({x["rid"] for x in rows if x["cases"]}), len(req)),
        "acceptance": ratio(sum(bool(x["cases"]) for x in ac), len(ac)),
        "execution": ratio(len(runs), len(cases)),
        "pass": ratio(runs.count("Passed"), len(runs)),
        "uat": ratio(len({x["rid"] for x in rows if x["uat"] == "Passed"}), len(req)),
        "complete": ratio(sum(not x["gaps"] for x in rows), len(rows)),
    }


def matrix(s, m, rid=None, vid=None):
    oid = m.organization_id
    if vid:
        check(rid, "Requirement required", 422)
        version(s, m, rid, vid)
    query = (
        select(R, Version, Issue, Delivery, User.name, Project.name, Customer.name, Scenario.code)
        .select_from(R)
        .join(Version, (Version.requirement_id == R.id) & (Version.organization_id == oid))
        .join(User, User.id == R.owner_id)
        .join(Project, (Project.id == R.project_id) & (Project.organization_id == oid))
        .join(Customer, (Customer.id == R.customer_id) & (Customer.organization_id == oid))
        .outerjoin(Issue, (Issue.version_id == Version.id) & (Issue.organization_id == oid))
        .outerjoin(Delivery, (Delivery.issue_id == Issue.id) & (Delivery.organization_id == oid))
        .outerjoin(Scenario, (Scenario.requirement_id == R.id) & (Scenario.organization_id == oid))
        .where(R.organization_id == oid, Version.id == str(vid) if vid else Version.number == R.version)
        .order_by(R.number.desc())
    )
    if rid:
        query = query.where(R.id == str(rid))
    records = s.execute(query).all()
    check(not rid or records, "Not found", 404)
    vids = [x[1].id for x in records]
    if not vids:
        return []
    jira_on = s.get(Org, oid).jira_enabled

    def all_of(model, key="version_id", values=vids):
        return list(s.scalars(scoped(model, m).where(getattr(model, key).in_(values))))

    approvals = {x.version_id: x.decision for x in sorted(all_of(Approval), key=lambda x: x.created_at)}
    # 修改後再分析會建立新版本，仍須核對修改後的最新驗證。
    edited = dict(
        s.execute(
            select(Version.requirement_id, func.min(Version.number))
            .where(
                Version.organization_id == oid,
                Version.requirement_id.in_({r.id for r, *_ in records}),
                Version.action.in_(("edit", "revise")),
            )
            .group_by(Version.requirement_id)
        ).all()
    )
    fresh = now() - timedelta(hours=24)
    marks = defaultdict(dict)
    for mark in sorted(all_of(AcceptanceMark), key=lambda x: x.ordinal):
        marks[mark.version_id][mark.code] = mark
    frs = all_of(Functional)
    crit = index(all_of(Criterion, "functional_id", [f.id for f in frs]), "functional_id")
    funcs = index(frs, "version_id")
    plans = all_of(Plan)
    cases = {x.id: x for x in all_of(Case, "plan_id", [p.id for p in plans]) if x.confirmed_by}
    mappings = index(all_of(Mapping, "case_id", cases), "criterion_id")
    last = {x.case_id: x for x in sorted(all_of(Execution, "case_id", cases), key=lambda x: x.sequence)}
    blocked = {x.case_id for x in all_of(Defect, "case_id", cases) if x.state != "Closed"}
    decisions = index(sorted(all_of(Decision), key=lambda x: -x.ordinal), "version_id")
    releases = index(all_of(Release), "version_id")
    repos = {
        x.id: x
        for x in s.scalars(scoped(Repo, m).where(Repo.scope == "managed", Repo.enabled.is_(True)))
    }
    links = index([x for x in all_of(Link) if x.state == "Confirmed"], "version_id")
    reports = index(all_of(Report), "version_id")
    rows = []
    cutoff = now() - timedelta(days=max(1, int(env("TEST_TTL_DAYS", "30"))))
    for r, v, issue, d, owner, project, customer, demo in records:
        rowset = []
        pairs = [
            (f, a) for f in sorted(funcs[v.id], key=lambda x: x.code) for a in crit[f.id] or [None]
        ] or [(None, None)]
        ids = defaultdict(list)
        for item in (v.result or {}).get("criteria", []):
            ids[(item["fr_id"], item["content"], item["category"])].append(item["id"])
        valid = []
        for link in links[v.id]:
            if link.repo_id not in repos:
                continue
            if (
                not link.pr
                and any(
                    p["sha"] == link.sha
                    for key in ("commits", "branches")
                    for p in repos[link.repo_id].data.get(key, [])
                )
            ) or any(
                p["number"] == link.pr and p["sha"] == link.sha
                for p in repos[link.repo_id].data.get("pulls", [])
            ):
                valid.append(link)
        development = []
        for link in valid:
            repository = repos[link.repo_id]
            pull = next(
                (
                    x
                    for x in repository.data.get("pulls", [])
                    if x["number"] == link.pr and x["sha"] == link.sha
                ),
                {},
            )
            development.append(
                {
                    "repo": repository.name,
                    "mode": repository.mode,
                    "pr": link.pr,
                    "sha": link.sha,
                    "state": "merged" if pull.get("merged") else pull.get("state"),
                    "title": pull.get("title"),
                }
            )
        shas = {x.sha for x in valid}
        pairs_by_repo = {(x.repo_id, x.sha) for x in valid}
        confirmed = {(x.repo_id, x.pr, None if x.pr else x.sha) for x in links[v.id]}
        matched = {(x.repo_id, x.pr, None if x.pr else x.sha) for x in valid}
        ci = [
            result
            for repo_id, sha in sorted(pairs_by_repo)
            for result in ci_evidence(repos[repo_id], sha, cutoff)
        ]
        current_reports = [x for x in reports[v.id] if (x.repo_id, x.sha) in pairs_by_repo]
        failed_report = any(
            x.data["failed"]
            for x in {
                (x.repo_id, x.sha, x.source, x.environment): x
                for x in sorted(current_reports, key=lambda x: x.executed)
            }.values()
        )
        for f, a in pairs:
            ac_code = (
                ids[(f.code, a.content, a.category)].pop(0)
                if a and ids[(f.code, a.content, a.category)]
                else a.id
                if a
                else ""
            )
            mapped = sorted([x.case_id for x in mappings[a.id] if x.case_id in cases]) if a else []
            results = {}
            for k in mapped:
                run = last.get(k)
                stale = run and (run.created_at < cutoff or ((run.sha or shas) and run.sha not in shas))
                results[k] = "Stale" if stale else run.status if run else "Not Started"
            gaps = []
            jira = issue.key if issue else None
            # 停用 Jira 的工作區以任務、程式、測試與簽核判斷交付，不要求工單證據。
            if jira_on:
                if not jira:
                    gaps.append("unlinked_jira")
                elif not d or d.sync_state != "ok":
                    gaps.append("sync_error")
                elif d.stage != "done":
                    gaps.append("jira_incomplete")
                elif not d.last_synced_at or d.last_synced_at < fresh:
                    gaps.append("jira_stale")
            if not valid or confirmed != matched:
                gaps.append("missing_code")
            if "failure" in ci:
                gaps.append("ci_failed")
            elif any(result != "success" for result in ci):
                if "expired" in ci:
                    gaps.append("ci_expired")
                if "missing_policy" in ci:
                    gaps.append("ci_policy")
                gaps.append("ci_unverified")
            if any(repos[x.repo_id].failures for x in valid):
                gaps.append("github_sync_error")
            elif any(not repos[x.repo_id].synced or repos[x.repo_id].synced < fresh for x in valid):
                gaps.append("github_stale")
            if failed_report:
                gaps.append("report_failed")
            if not a:
                gaps.append("missing_criteria")
            if not mapped:
                gaps.append("missing_case")
            if any(k in blocked for k in mapped):
                gaps.append("defect")
            if "Failed" in results.values():
                gaps.append("failed")
            if "Stale" in results.values():
                gaps.append("stale")
            if any(x not in ("Failed", "Stale", "Passed") for x in results.values()):
                gaps.append("incomplete")
            if v.action in ("revise", "edit") and (not mapped or gaps):
                gaps.append("revalidate")
            rowset.append(
                {
                    "rid": r.id,
                    "vid": v.id,
                    "number": r.number,
                    "title": r.title,
                    "version": v.number,
                    "current": v.number == r.version,
                    "project": project,
                    "project_id": r.project_id,
                    "revised": r.id in edited and edited[r.id] <= v.number,
                    "approved": approvals.get(v.id) == "Approved"
                    and r.status in ("Approved", "Jira Created"),
                    "customer": customer,
                    "owner": owner,
                    "owner_id": r.owner_id,
                    "demo": demo,
                    "created": r.created_at,
                    "changed": v.created_at,
                    "status": r.status if v.number == r.version else "Historical",
                    "fr": f.code if f else None,
                    "ac": ac_code,
                    "ac_id": a.id if a else None,
                    "criterion": a.content if a else None,
                    "category": a.category if a else None,
                    "jira": jira,
                    "jira_sample": bool(issue and issue.mode == "Mock"),
                    "github_sample": any(repos[link.repo_id].mode == "Mock" for link in valid),
                    "issue_id": issue.id if issue else None,
                    "updated": r.updated_at,
                    "stage": d.stage if d else None,
                    "jira_status": d.status if d else None,
                    "assignee": d.assignee if d else None,
                    "due": d.due_date if d else r.delivery,
                    "synced": d.last_synced_at if d else None,
                    "prs": sorted({x.pr for x in valid if x.pr}),
                    "commits": sorted(shas),
                    "development": development,
                    "repos": sorted({x.repo_id for x in valid}),
                    "ci": ci,
                    "reports": [x.id for x in current_reports],
                    "cases": [cases[k].title for k in mapped],
                    "results": results,
                    "executions": [last[k].id for k in mapped if k in last],
                    "gaps": gaps,
                    "coverage": ratio(list(results.values()).count("Passed"), len(mapped)),
                }
            )
        evidence = sorted(
            {k for row in rowset for k in row["executions"] + row["reports"] + row["commits"]}
            | {x.id for x in valid}
        )
        baseline = hashlib.sha256("|".join(evidence).encode()).hexdigest()

        def decision(phase, v=v, baseline=baseline):
            latest = next((x for x in decisions[v.id] if x.phase == phase), None)
            return (
                latest.status
                if latest and latest.baseline == baseline
                else "Stale"
                if latest
                else "Pending"
            )

        sit, uat = decision("SIT"), decision("UAT")
        if sit == "Passed" and any("stale" in row["gaps"] for row in rowset):
            sit = "Stale"
        last_by_phase = {x.phase: x.ordinal for x in reversed(decisions[v.id])}
        if (
            sit != "Passed" or last_by_phase.get("SIT", 0) > last_by_phase.get("UAT", 0)
        ) and uat == "Passed":
            uat = "Stale"
        pending_checks = (
            any(
                marks[v.id].get(row["ac"]) is None or marks[v.id][row["ac"]].state != "passed"
                for row in rowset
            )
            if marks[v.id]
            else False
        )
        if uat == "Passed" and (
            pending_checks
            or any(
                mark.created_at > next(x.created_at for x in decisions[v.id] if x.phase == "UAT")
                for mark in marks[v.id].values()
            )
        ):
            uat = "Stale"
        for row in rowset:
            if pending_checks:
                row["gaps"].append("acceptance_pending")
            row.update(sit=sit, uat=uat, baseline=baseline, releases=[x.name for x in releases[v.id]])
            if sit != "Passed":
                row["gaps"].append("sit")
            if uat != "Passed":
                row["gaps"].append("uat")
            if d and d.stage == "done" and row["gaps"]:
                row["gaps"].append("closed_without_evidence")
        rows.extend(sorted(rowset, key=lambda x: x["ac"]))
    return rows


@router.get("/trace")
def trace(
    s: DB,
    m: Actor,
    rid: UUID | None = None,
    vid: UUID | None = None,
    fmt: Literal["json", "csv", "xlsx"] = "json",
):
    rows = matrix(s, m, rid, vid)
    if fmt != "json":
        fields = [
            "number",
            "title",
            "version",
            "owner",
            "customer",
            "project",
            "fr",
            "ac",
            "criterion",
            "jira",
            "prs",
            "commits",
            "cases",
            "results",
            "sit",
            "uat",
            "coverage",
            "gaps",
            "releases",
        ]
        return export([fields] + [[x[k] for k in fields] for x in rows], fmt, "RTM")
    versions = (
        [
            {"id": vid, "number": number}
            for vid, number in s.execute(
                scoped(Version, m)
                .where(Version.requirement_id == str(rid))
                .with_only_columns(Version.id, Version.number)
                .order_by(Version.number.desc())
            )
        ]
        if rid
        else []
    )
    return {"rows": rows, "metrics": pct(rows), "as_of": now(), "versions": versions}
