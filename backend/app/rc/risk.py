from datetime import date, timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import Field

from ..auth import DB, Actor, Admin, Editor, check, log
from ..db import Version, now
from ..jira_read import today
from ..requests import find, scoped
from .common import Body, Long, Text, add, get, public, utc
from .models import Link, Policy, Raid, Repo
from .state import label
from .state import states as derive_states
from .trace import gap_names, matrix

router = APIRouter()

RULES = {
    "overdue": (4, 5, "重排交付順序並確認交期", "Review dates and sequence"),
    "blocked": (5, 4, "指定解除阻擋的負責人", "Assign an unblocker"),
    "missing_owner": (3, 3, "指派工程負責人", "Assign an engineer"),
    "ci_failed": (4, 4, "檢查失敗工作及修正提交", "Inspect failing jobs"),
    "missing_tests": (3, 3, "產出案例並由人員核對", "Draft and review tests"),
    "scope_change": (3, 4, "重新確認變更影響", "Reassess scope"),
    "pending_approval": (2, 3, "完成需求決策", "Review the requirement"),
    "delayed_uat": (4, 4, "預約業務驗收並補足證據", "Schedule acceptance"),
    "defect": (4, 5, "修復並安排複測", "Fix and retest"),
    "stale_pr": (3, 4, "請審查者檢視 PR", "Request review"),
    "dependency_delay": (4, 4, "確認上游交期與替代方案", "Check upstream dates"),
    "tests_failed": (4, 4, "檢查測試證據", "Inspect evidence"),
    "unverified_code": (3, 4, "確認工單對應的程式變更", "Verify code links"),
}
RULE_LABELS = {
    "overdue": ("已逾期", "Overdue"),
    "blocked": ("受阻", "Blocked"),
    "missing_owner": ("未指派", "No owner"),
    "ci_failed": ("CI 失敗", "CI failed"),
    "missing_tests": ("缺少測試", "Missing tests"),
    "scope_change": ("範圍變更", "Scope change"),
    "pending_approval": ("待核准", "Pending approval"),
    "delayed_uat": ("待業務驗收", "Awaiting UAT"),
    "defect": ("缺陷未解", "Open defect"),
    "stale_pr": ("PR 停滯", "Stale pull request"),
    "dependency_delay": ("相依延遲", "Dependency delay"),
    "tests_failed": ("測試異常", "Test failures"),
    "unverified_code": ("未核對開發成果", "Unverified code"),
}


def thresholds(s, m):
    x = s.scalar(scoped(Policy, m))
    return {"high": x.high if x else 15, "medium": x.medium if x else 6}


def severity(score, t):
    return "High" if score >= t["high"] else "Medium" if score >= t["medium"] else "Low"


class Limits(Body):
    high: int = Field(ge=2, le=25)
    medium: int = Field(ge=1, le=24)


@router.put("/risks/limits")
def limits(body: Limits, s: DB, m: Admin):
    check(body.medium < body.high, "Invalid thresholds", 422)
    x = s.scalar(scoped(Policy, m)) or add(s, m, Policy)
    x.medium, x.high = body.medium, body.high
    log(s, m, "risk-settings", **body.model_dump())
    s.commit()
    return thresholds(s, m)


class Entry(Body):
    requirement_id: UUID
    dependency_id: UUID | None = None
    category: Literal["Risk", "Assumption", "Issue", "Dependency"]
    title: Text
    probability: int = Field(ge=1, le=5)
    impact: int = Field(ge=1, le=5)
    mitigation: Long
    evidence: Long
    owner: Text
    due: date | None = None
    status: Literal["Open", "Monitoring", "Closed"] = "Open"


@router.post("/risks")
def save(body: Entry, s: DB, m: Editor, item: UUID | None = None):
    r = find(s, m, body.requirement_id)
    if body.dependency_id:
        dep = find(s, m, body.dependency_id)
        check(dep.id != r.id, "Invalid dependency", 422)
    data = body.model_dump()
    data.update(
        requirement_id=r.id,
        dependency_id=str(body.dependency_id) if body.dependency_id else None,
    )
    if item:
        x = get(s, m, Raid, item, True)
        check(x.requirement_id == r.id, "Not found", 404)
        for k, value in data.items():
            setattr(x, k, value)
    else:
        x = add(s, m, Raid, **data)
    log(s, m, "raid-update", r, item=x.id, status=x.status)
    s.commit()
    return {"id": x.id}


def risks(s, m, rows, en=False, states=None):
    """自動風險的交期、受阻與待驗收判斷沿用 state.derive，與總覽一致。"""
    t = thresholds(s, m)
    day = today()
    items = {x["rid"]: x for x in rows}
    status = states if states is not None else derive_states(s, m, rows, day)
    flags = {}
    changes = set(
        s.scalars(
            scoped(Version, m)
            .where(Version.action.in_(["edit", "revise"]))
            .with_only_columns(Version.requirement_id)
        )
    )
    for row in rows:
        flags.setdefault(row["rid"], set()).update(row["gaps"])
    old = {
        x.id: {
            p["number"]
            for p in x.data.get("pulls", [])
            if p["state"] == "open" and utc(p["updated"]) < now() - timedelta(days=7)
        }
        for x in s.scalars(scoped(Repo, m).where(Repo.scope == "managed"))
    }
    stale = {
        x.version_id
        for x in s.scalars(scoped(Link, m).where(Link.state == "Confirmed"))
        if x.pr in old.get(x.repo_id, set())
    }
    out = []
    manual = []
    dependencies = set()
    for entry in s.scalars(scoped(Raid, m)):
        if entry.requirement_id not in items:
            continue
        record = public(entry, *Entry.model_fields, "updated_at")
        score = entry.probability * entry.impact
        record.update(score=score, severity=severity(score, t))
        manual.append(record)
        if entry.status != "Closed":
            if entry.category == "Dependency":
                upstream = status.get(entry.dependency_id)
                if (entry.due and entry.due < day) or (upstream and (upstream.blocked or upstream.late)):
                    dependencies.add(entry.requirement_id)
            out.append(
                dict(
                    **record,
                    number=items[entry.requirement_id]["number"],
                    automatic=False,
                )
            )
    for rid, row in items.items():
        g = flags[rid]
        st = status[rid]
        checks = {
            "overdue": st.late,
            "blocked": st.blocked,
            "missing_owner": row["jira"] and not row["assignee"] and not st.developed,
            "ci_failed": "ci_failed" in g,
            "missing_tests": bool(g & {"missing_case", "missing_criteria"}),
            "scope_change": rid in changes and not st.accepted,
            "pending_approval": row["status"] == "Pending Review",
            "delayed_uat": st.awaiting,
            "defect": "defect" in g,
            "stale_pr": row["vid"] in stale,
            "dependency_delay": rid in dependencies,
            "tests_failed": bool(g & {"failed", "report_failed", "stale"}),
            "unverified_code": row["jira"] and "missing_code" in g,
        }
        for name, hit in checks.items():
            if not hit:
                continue
            p, i, zh, eng = RULES[name]
            out.append(
                {
                    "id": "R-" + str(row["number"]) + "-" + name,
                    "requirement_id": rid,
                    "number": row["number"],
                    "automatic": True,
                    "category": "Risk",
                    "title": name,
                    "probability": p,
                    "impact": i,
                    "score": p * i,
                    "severity": severity(p * i, t),
                    "mitigation": eng if en else zh,
                    "owner": row["assignee"] or row["owner"],
                    "due": st.due or row["due"],
                    "status": "Open",
                    "evidence": " · ".join(
                        filter(
                            None,
                            [
                                f"REQ-{row['number']:04}",
                                row["jira"] or label(row["status"], en),
                                label(row["jira_status"], en),
                                gap_names(g, en),
                            ],
                        )
                    ),
                    "updated_at": row["synced"] or row["changed"],
                }
            )
    out.sort(key=lambda x: -x["score"])
    return {
        "items": out,
        "raid": manual,
        "limits": t,
        "summary": list(dict.fromkeys(x["mitigation"] for x in out))[:3],
    }


@router.get("/risks")
def listing(s: DB, m: Actor, en: bool = False):
    return risks(s, m, matrix(s, m), en)
