from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import Field
from sqlalchemy import select

from ..auth import DB, Actor, Editor, check, log
from ..db import Org, User
from ..requests import scoped
from .briefing import summarize
from .common import Long, Target, Tester, Text, add, get, public, version
from .models import Case, Decision, Defect, Execution, Mapping, Plan, Release, Report
from .trace import index, matrix, pct

router = APIRouter()
Status = Literal[
    "Not Started", "In Progress", "Passed", "Failed", "Blocked", "Skipped", "Retest Required"
]
KINDS = {
    "normal": "依正常流程輸入有效資料",
    "exception": "中斷服務並驗證錯誤處理",
    "boundary": "比較界線前後與臨界值",
    "permission": "以有權與無權會員分別操作",
    "validation": "輸入空白、無效及有效值",
    "integration": "核對上下游請求、結果與一致性",
}


def project_gate(s, m, r, v):
    if v.number == r.version:
        for project in summarize(s, m)["projects"]:
            if project["project_id"] == r.project_id:
                return {**project["readiness"], "project": project["name"]}
    return {"ready": False, "state": "pending", "checks": []}


def pass_blockers(rows, phase):
    """沿用簽核檢查，讓畫面在填寫證據前就能指出未完成事項。"""
    allowed = {
        "sit",
        "uat",
        "closed_without_evidence",
        "unlinked_jira",
        "missing_code",
        "jira_incomplete",
        "sync_error",
    }
    if phase == "SIT":
        allowed.add("acceptance_pending")
    gaps = sorted({gap for row in rows for gap in row["gaps"] if gap not in allowed})
    if phase == "UAT" and rows[0]["sit"] != "Passed":
        gaps.append("sit")
    return gaps


def overview(s, m, rid, vid=None):
    r, v = version(s, m, rid, vid)
    rows = matrix(s, m, r.id, v.id)
    gate = project_gate(s, m, r, v)
    plans = list(s.scalars(scoped(Plan, m).where(Plan.version_id == v.id)))
    cases = list(
        s.scalars(
            scoped(Case, m).where(Case.plan_id.in_([p.id for p in plans])).order_by(Case.created_at)
        )
    )
    cids = [x.id for x in cases]
    mapping = index(s.scalars(scoped(Mapping, m).where(Mapping.case_id.in_(cids))), "case_id")
    runs = index(
        s.scalars(
            scoped(Execution, m).where(Execution.case_id.in_(cids)).order_by(Execution.sequence.desc())
        ),
        "case_id",
    )
    defects = s.scalars(
        scoped(Defect, m).where(Defect.case_id.in_(cids)).order_by(Defect.created_at.desc())
    ).all()
    decisions = s.scalars(
        scoped(Decision, m).where(Decision.version_id == v.id).order_by(Decision.ordinal.desc())
    ).all()
    ids = {x.signer_id for x in decisions} | {x.tester_id for run in runs.values() for x in run}
    users = dict(s.execute(select(User.id, User.name).where(User.id.in_(ids))).all())
    return {
        "version": v.number,
        "criteria": rows,
        "pass_blockers": {phase: pass_blockers(rows, phase) for phase in ("SIT", "UAT")},
        "plans": [public(x, "name", "suite", "environment") for x in plans],
        "cases": [
            dict(
                **public(
                    x,
                    "plan_id",
                    "title",
                    "category",
                    "expected",
                    "steps",
                    "preconditions",
                    "confirmed_by",
                ),
                acs=[a.criterion_id for a in mapping[x.id]],
                history=[
                    dict(
                        **public(
                            a,
                            "status",
                            "actual",
                            "evidence",
                            "environment",
                            "sha",
                            "sequence",
                            "report_id",
                        ),
                        tester=users[a.tester_id],
                    )
                    for a in runs[x.id]
                ],
            )
            for x in cases
        ],
        "defects": [
            public(x, "case_id", "state", "title", "owner", "execution_id", "retest_id") for x in defects
        ],
        "decisions": [
            dict(
                **public(x, "phase", "status", "comment", "reason", "evidence", "ordinal"),
                signer=users[x.signer_id],
            )
            for x in decisions
        ],
        "ready": gate["ready"],
        "readiness": gate,
        "metrics": pct(rows),
    }


@router.get("/quality/{rid}")
def details(rid: UUID, s: DB, m: Actor, vid: UUID | None = None):
    return overview(s, m, rid, vid)


class Draft(Target):
    name: Text = "Release validation"
    suite: Text = "Regression"
    environment: Text = "QA"
    generate: bool = True
    criteria: list[UUID] = Field(default_factory=list, max_length=200)
    title: Text | None = None
    category: Literal["normal", "exception", "boundary", "permission", "validation", "integration"] = (
        "normal"
    )
    steps: Long | None = None
    expected: Long | None = None
    preconditions: Long | None = None


def templates(rows):
    for kind, hint in KINDS.items():
        matched = [x for x in rows if x["category"] == kind] or rows
        yield {
            "title": kind + " · " + ", ".join(x["ac"] for x in matched)[:156],
            "category": kind,
            "preconditions": "隔離環境、測試帳號與測試資料",
            "steps": hint + "。依序執行各驗收條件的操作。",
            "expected": "\n".join(x["criterion"] for x in matched)[:6000],
            "acs": [x["ac_id"] for x in matched],
        }


@router.post("/quality/plans")
def plan(body: Draft, s: DB, m: Tester):
    r, v = version(s, m, body.requirement_id, body.version_id, True)
    rows = matrix(s, m, r.id, v.id)
    ids = {str(x) for x in body.criteria}
    criteria = [x for x in rows if x["ac_id"] and (not ids or x["ac_id"] in ids)]
    check(criteria and (not ids or len(ids) == len(criteria)), "Select acceptance criteria", 409)
    p = s.scalar(
        scoped(Plan, m).where(Plan.version_id == v.id, Plan.name == body.name, Plan.suite == body.suite)
    )
    if not p:
        p = add(
            s, m, Plan, version_id=v.id, name=body.name, suite=body.suite, environment=body.environment
        )
    if body.generate:
        items = list(templates(criteria))
    else:
        check(
            body.title and body.steps and body.expected and body.preconditions and ids,
            "Complete the test case",
            422,
        )
        items = [
            dict(
                **body.model_dump(include={"title", "steps", "expected", "preconditions", "category"}),
                acs=list(ids),
            )
        ]
    existing = set(s.scalars(scoped(Case, m).where(Case.plan_id == p.id).with_only_columns(Case.title)))
    new = []
    for item in items:
        if item["title"] in existing:
            continue
        acs = item.pop("acs")
        x = add(s, m, Case, plan_id=p.id, **item)
        new.append(x.id)
        s.add_all(
            [Mapping(organization_id=m.organization_id, case_id=x.id, criterion_id=ac) for ac in acs]
        )
    log(s, m, "test-draft", r, cases=new, version=v.number)
    s.commit()
    return {"created": new, "plan": p.id}


class Confirm(Target):
    ids: list[UUID] = Field(min_length=1, max_length=300)
    confirm: bool


@router.post("/quality/confirm")
def confirm(body: Confirm, s: DB, m: Editor):
    r, v = version(s, m, body.requirement_id, body.version_id, True)
    check(body.confirm, "Confirmation required", 422)
    ids = {str(x) for x in body.ids}
    cases = s.scalars(
        scoped(Case, m).where(
            Case.id.in_(ids),
            Case.plan_id.in_(scoped(Plan, m).where(Plan.version_id == v.id).with_only_columns(Plan.id)),
        )
    ).all()
    check(len(cases) == len(ids), "Not found", 404)
    for x in cases:
        x.confirmed_by = x.confirmed_by or m.user_id
    log(s, m, "test-confirm", r, cases=list(ids))
    s.commit()
    return {"count": len(ids)}


class Run(Target):
    case_id: UUID
    status: Status
    actual: Long
    evidence: Long
    environment: Text
    sha: str | None = Field(default=None, pattern="^[a-f0-9]{40}$")
    report_id: UUID | None = None
    owner: Text | None = None


@router.post("/quality/run")
def execute(body: Run, s: DB, m: Tester):
    r, v = version(s, m, body.requirement_id, body.version_id, True)
    case = get(s, m, Case, body.case_id, True)
    check(get(s, m, Plan, case.plan_id).version_id == v.id, "Not found", 404)
    check(case.confirmed_by, "Confirm cases first", 409)
    links = matrix(s, m, r.id, v.id)[0]["commits"]
    sha = body.sha
    if body.report_id:
        report = get(s, m, Report, body.report_id)
        check(report.version_id == v.id and (not sha or sha == report.sha), "Not found", 404)
        sha = report.sha
    if links:
        sha = sha or (links[0] if len(links) == 1 else None)
    check((not sha and not links) or sha in links, "Choose a confirmed commit", 409)
    last = s.scalar(
        scoped(Execution, m).where(Execution.case_id == case.id).order_by(Execution.sequence.desc())
    )
    x = add(
        s,
        m,
        Execution,
        case_id=case.id,
        tester_id=m.user_id,
        sequence=last.sequence + 1 if last else 1,
        status=body.status,
        actual=body.actual,
        evidence=body.evidence,
        environment=body.environment,
        sha=sha,
        report_id=str(body.report_id) if body.report_id else None,
    )
    defect = s.scalar(scoped(Defect, m).where(Defect.case_id == case.id, Defect.state != "Closed"))
    if x.status == "Failed":
        if defect:
            defect.state = "Open"
            defect.execution_id = x.id
        else:
            add(
                s,
                m,
                Defect,
                case_id=case.id,
                owner=body.owner or s.get(User, m.user_id).name,
                title=body.actual[:240],
                state="Open",
                execution_id=x.id,
            )
    if defect and x.status == "Passed" and defect.state == "Retest Required":
        defect.retest_id = x.id
        defect.state = "Closed"
    log(s, m, "test-run", r, execution=x.id, status=x.status, case=case.id)
    s.commit()
    return {"id": x.id}


@router.post("/quality/defects/{did}/retest")
def retest(did: UUID, body: Target, s: DB, m: Tester):
    r, v = version(s, m, body.requirement_id, body.version_id, True)
    defect = get(s, m, Defect, did, True)
    case = get(s, m, Case, defect.case_id)
    check(get(s, m, Plan, case.plan_id).version_id == v.id, "Not found", 404)
    check(defect.state == "Open", "Already handled", 409)
    defect.state = "Retest Required"
    log(s, m, "retest-request", r, defect=defect.id)
    s.commit()
    return {"state": defect.state}


class Sign(Target):
    phase: Literal["SIT", "UAT"]
    status: Literal["Passed", "Rejected"]
    comment: Long
    reason: str = Field(default="", max_length=2000)
    evidence: Long
    confirm: bool


@router.post("/quality/sign")
def sign(body: Sign, s: DB, m: Editor):
    check(body.confirm, "Confirmation required", 422)
    r, v = version(s, m, body.requirement_id, body.version_id, True)
    rows = matrix(s, m, r.id, v.id)
    if body.status == "Passed":
        blockers = pass_blockers(rows, body.phase)
        check(not set(blockers) - {"sit"}, "Resolve test gaps", 409)
        check("sit" not in blockers, "SIT sign-off required", 409)
    else:
        check(body.reason, "Return reason required", 422)
    last = s.scalar(
        scoped(Decision, m).where(Decision.version_id == v.id).order_by(Decision.ordinal.desc())
    )
    check(
        not last
        or (body.phase == "UAT" and rows[0]["uat"] == "Stale")
        or (last.phase, last.status, last.baseline) != (body.phase, body.status, rows[0]["baseline"]),
        "Already signed",
        409,
    )
    x = add(
        s,
        m,
        Decision,
        version_id=v.id,
        signer_id=m.user_id,
        baseline=rows[0]["baseline"],
        ordinal=last.ordinal + 1 if last else 1,
        **body.model_dump(include={"phase", "status", "comment", "reason", "evidence"}),
    )
    log(s, m, "sign-" + body.phase, r, version=v.number, decision=x.id, status=x.status)
    s.commit()
    return {"id": x.id}


class Publish(Target):
    name: Text
    confirm: bool


@router.post("/quality/release")
def release(body: Publish, s: DB, m: Editor):
    s.scalar(select(Org).where(Org.id == m.organization_id).with_for_update())
    r, v = version(s, m, body.requirement_id, body.version_id, True)
    check(body.confirm and project_gate(s, m, r, v)["ready"], "Release not ready", 409)
    decision = s.scalar(
        scoped(Decision, m)
        .where(Decision.version_id == v.id, Decision.phase == "UAT")
        .order_by(Decision.ordinal.desc())
    )
    item = add(
        s, m, Release, name=body.name, version_id=v.id, actor_id=m.user_id, decision_id=decision.id
    )
    log(s, m, "release-recorded", r, release=item.id)
    s.commit()
    return {"id": item.id}
