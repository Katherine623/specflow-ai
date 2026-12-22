"""以組織、版本和實際工作為界的專案決策。"""

import re
from datetime import date, timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import Field
from sqlalchemy import select

from ..auth import DB, Actor, Editor, check, log
from ..db import DEMO, Analysis, Approval, Member, Org, Project, User, Version, uuid
from ..jira_read import today
from ..requests import Input, editable, insert, record, scoped, snapshot
from .common import Body, Long, Text, add, get, public, version
from .impact import analyze
from .models import AcceptanceMark, ChangeChoice, Dependency, ProjectPlan, Scenario, Task, TaskEvent
from .trace import matrix
from .work import check_assignee, tasks

router = APIRouter()


class Proposal(Body):
    proposal: Long
    revision: int


class Choice(Proposal):
    option: Literal["phase", "scope", "plan"]
    reason: Long
    apply: bool = False


def change_analysis(s, m, r, v, proposal):
    prior = s.scalar(
        scoped(Version, m)
        .join(Approval, Approval.version_id == Version.id)
        .where(
            Version.requirement_id == r.id,
            Approval.organization_id == m.organization_id,
            Approval.decision == "Approved",
            Version.number <= v.number,
        )
        .order_by(Version.number.desc())
    )
    analysis = analyze(s, m, r.id, v.id, prior.id if prior and prior.number < v.number else None)
    trace = matrix(s, m, r.id, prior.id if prior else v.id)[0]
    plan = s.scalar(scoped(ProjectPlan, m).where(ProjectPlan.project_id == r.project_id))
    work = tasks(s, m)
    names = {x["id"]: x["name"] for x in work["members"]}
    linked = {x["id"] for x in work["tasks"] if x["requirement_id"] == r.id}
    impacted = set(linked)
    while followers := {
        x["id"]
        for x in work["tasks"]
        if x["id"] not in impacted and impacted.intersection(x["requires"])
    }:
        impacted.update(followers)
    affected = [
        {
            "id": x["id"],
            "title": x["title"],
            "owner": names.get(x["assignee_id"]),
            "due": x["due"],
            "requires": x["requires"],
            "rid": x["requirement_id"],
        }
        for x in work["tasks"]
        if x["id"] in impacted
    ]
    checks = {
        f"v{doc.number} · {x['id']}": x["content"]
        for doc in (prior, v)
        if doc
        for x in (doc.result or {}).get("criteria", [])
    }
    signals = []
    if re.search("權限|主管|角色|登入|permission|access|delegate|role", proposal, re.IGNORECASE):
        signals.append("access")
    if re.search("天|到期|期限|日期|時程|day|expir|deadline", proposal, re.IGNORECASE):
        signals.append("time")
    if re.search("介接|串接|API|整合|integration", proposal, re.IGNORECASE):
        signals.append("integration")
    if not signals:
        signals.append("scope")
    for dimension in analysis["dimensions"]:
        category = dimension["dimension"]
        extra = []
        if category == "Dependency":
            extra = [
                (x["title"], x["owner"], "/tasks?task=" + x["id"])
                for x in affected
                if x["requires"] or x["id"] not in linked
            ]
        elif category == "Schedule":
            if plan and plan.due:
                extra.append((v.snapshot["project"], plan.due.isoformat(), "/projects"))
            extra.extend(
                (x["title"], x["due"].isoformat(), "/tasks?task=" + x["id"])
                for x in affected
                if x["due"]
            )
        elif category == "Testing":
            extra = [
                (code, content, "/requirements/" + r.id + "?tab=versions")
                for code, content in checks.items()
            ]
        elif category == "Security" and "access" in signals:
            extra = [("權限 / Access", proposal, "/requirements/" + r.id)]
        if extra:
            dimension.update(classification="Inferred", verification="Pending")
            if dimension["level"] == "Unknown":
                dimension["level"] = "Medium"
            dimension["components"].extend(
                {"component": title, "source": url, "reason": "review", "evidence": source}
                for title, source, url in extra
            )
    return {
        "approved": prior.number if prior else None,
        "baseline": prior.id if prior else v.id,
        "original": prior.snapshot["original"] if prior else None,
        "current": r.original,
        "latest": v.number,
        "proposal": proposal,
        "signals": signals,
        "work": affected,
        "owner": trace["owner"],
        "schedule": plan.due if plan else r.delivery,
        "jira": trace["jira"],
        "prs": trace["prs"],
        "commits": trace["commits"],
        "checks": checks,
        "dimensions": analysis["dimensions"],
        "related": analysis["related"],
        "history": decisions(r.id, s, m),
    }


@router.get("/changes/{rid}")
def decisions(rid: UUID, s: DB, m: Actor):
    r, _ = version(s, m, rid)
    return [
        dict(**public(x, "proposal", "option", "reason", "evidence"), actor=name, version=n)
        for x, name, n in s.execute(
            select(ChangeChoice, User.name, Version.number)
            .join(User, User.id == ChangeChoice.actor_id)
            .join(Version, Version.id == ChangeChoice.version_id)
            .where(
                ChangeChoice.organization_id == m.organization_id,
                Version.organization_id == m.organization_id,
                Version.requirement_id == r.id,
            )
            .order_by(ChangeChoice.created_at.desc())
        )
    ]


@router.post("/changes/{rid}")
def preview(rid: UUID, body: Proposal, s: DB, m: Actor):
    r, v = version(s, m, rid)
    check(r.revision == body.revision, "Conflict. Please refresh.", 409)
    return change_analysis(s, m, r, v, body.proposal)


@router.post("/changes/{rid}/decision")
def decide(rid: UUID, body: Choice, s: DB, m: Editor):
    r, v = version(s, m, rid, write=True)
    editable(r)
    check(r.revision == body.revision, "Conflict. Please refresh.", 409)
    data = change_analysis(s, m, r, v, body.proposal)
    check(
        not any(
            x["version"] == v.number
            and (x["proposal"], x["option"], x["reason"]) == (body.proposal, body.option, body.reason)
            and x["evidence"]["applied"] == body.apply
            for x in data["history"]
        ),
        "Already recorded",
        409,
    )
    item = add(
        s,
        m,
        ChangeChoice,
        actor_id=m.user_id,
        version_id=v.id,
        baseline_id=data["baseline"],
        proposal=body.proposal,
        option=body.option,
        reason=body.reason,
        evidence={
            "approved": data["approved"],
            "applied": body.apply,
            "signals": data["signals"],
            "tasks": [x["id"] for x in data["work"]],
            "jira": data["jira"],
            "checks": list(data["checks"]),
            "commits": data["commits"],
        },
    )
    log(s, m, "change-decision", r, decision=item.id, version=v.number)
    if body.apply:
        new = r.original + "\n" + body.proposal
        check(len(new) <= 30000 and body.proposal not in r.original, "Check change text", 422)
        r.original = new
        r.status = "Draft"
        r.priority = "Unassigned"
        record(s, m, r, "revise")
    s.commit()
    return {"version": r.version, "id": item.id}


class Milestone(Body):
    title: Text
    due: date
    done: bool = False


class Schedule(Body):
    name: Text
    owner_id: UUID | None = None
    start: date | None = None
    due: date | None = None
    status: Literal["planned", "active", "paused", "closed"] = "planned"
    rollback_confirmed: bool = False
    milestones: list[Milestone] = Field(default_factory=list, max_length=100)
    revision: int = 0
    project_id: UUID | None = None


def lock_org(s, m):
    return s.scalar(select(Org).where(Org.id == m.organization_id).with_for_update())


@router.post("/plans")
def plan(body: Schedule, s: DB, m: Editor):
    lock_org(s, m)
    check(not body.start or not body.due or body.due >= body.start, "Check dates", 422)
    owner = check_assignee(s, m, body.owner_id) if body.owner_id else None
    if body.project_id:
        project = get(s, m, Project, body.project_id)
        check(project.name == body.name, "Project mismatch", 409)
    else:
        check(
            not s.scalar(scoped(Project, m).where(Project.name == body.name)),
            "Project already exists",
            409,
        )
        project = add(s, m, Project, name=body.name)
    p = s.scalar(scoped(ProjectPlan, m).where(ProjectPlan.project_id == project.id))
    check((p.revision if p else 0) == body.revision, "Conflict. Please refresh.", 409)
    if not p:
        p = add(s, m, ProjectPlan, project_id=project.id)
    p.start, p.due, p.owner_id, p.status = body.start, body.due, owner, body.status
    p.rollback_confirmed = body.rollback_confirmed
    p.milestones = sorted((x.model_dump(mode="json") for x in body.milestones), key=lambda x: x["due"])
    log(s, m, "update-project", project=project.id)
    s.commit()
    return {"id": project.id, "revision": p.revision}


class Edges(Body):
    requires: list[UUID] = Field(max_length=100)
    revision: int


@router.put("/tasks/{tid}/dependencies")
def dependencies(tid: UUID, body: Edges, s: DB, m: Editor):
    lock_org(s, m)
    task = get(s, m, Task, tid, True)
    check(task.revision == body.revision, "Conflict. Please refresh.", 409)
    index = {x["id"]: x for x in tasks(s, m)["tasks"]}
    requested = {str(x) for x in body.requires}
    check(requested <= index.keys(), "Not found", 404)
    check(
        all(index[x]["project_id"] == index[task.id]["project_id"] for x in requested),
        "Project mismatch",
        422,
    )
    check(
        task.status != "done" or all(index[x]["status"] == "done" for x in requested),
        "Unfinished prerequisites",
        409,
    )
    pending = list(requested)
    seen = set()
    while pending:
        node = pending.pop()
        check(node != task.id, "Circular dependency", 409)
        if node not in seen:
            seen.add(node)
            pending.extend(index[node]["requires"])
    old = set(index[task.id]["requires"])
    if requested == old:
        return {"revision": task.revision}
    for x in s.scalars(scoped(Dependency, m).where(Dependency.task_id == task.id)):
        if x.required_id not in requested:
            s.delete(x)
    for rid in requested - old:
        add(s, m, Dependency, task_id=task.id, required_id=rid)
    from ..db import now
    from .work import record as event

    task.updated_at = now()
    result = event(s, m, task, {"requires": [sorted(old), sorted(requested)]}, "")
    s.commit()
    return result


class Mark(Body):
    version_id: UUID
    code: Text
    ordinal: int = Field(ge=0)
    state: Literal["pending", "passed", "failed", "retest"]
    comment: str = Field(default="", max_length=2000)
    evidence: str = Field(default="", max_length=2000)
    reason: str = Field(default="", max_length=2000)


@router.get("/checklist/{rid}")
def checklist(rid: UUID, s: DB, m: Actor):
    r, v = version(s, m, rid)
    history = {}
    previous = {}
    for x, name, n in s.execute(
        select(AcceptanceMark, User.name, Version.number)
        .join(User, User.id == AcceptanceMark.actor_id)
        .join(Version, Version.id == AcceptanceMark.version_id)
        .where(
            AcceptanceMark.organization_id == m.organization_id,
            Version.organization_id == m.organization_id,
            Version.requirement_id == r.id,
        )
        .order_by(Version.number.desc(), AcceptanceMark.ordinal.desc())
    ):
        dest = history if n == v.number else previous
        dest.setdefault(x.code, []).append(
            dict(**public(x, "state", "comment", "evidence", "reason", "ordinal"), actor=name, version=n)
        )
    rows = matrix(s, m, r.id, v.id)
    trace = rows[0]
    return {
        "version_id": v.id,
        "version": v.number,
        "jira": trace["jira"],
        "stage": trace["stage"],
        "prs": trace["prs"],
        "commits": trace["commits"],
        "ci": trace["ci"],
        "sit": trace["sit"],
        "uat": trace["uat"],
        "releases": trace["releases"],
        "previous": previous,
        "items": [
            {
                "code": x["ac"],
                "content": x["criterion"],
                "history": history.get(x["ac"], []),
                "state": history[x["ac"]][0]["state"]
                if history.get(x["ac"])
                else "retest"
                if previous
                else "pending",
            }
            for x in rows
            if x["ac_id"]
        ],
    }


@router.post("/checklist/{rid}")
def accept(rid: UUID, body: Mark, s: DB, m: Editor):
    r, v = version(s, m, rid, body.version_id, True)
    check(any(x["id"] == body.code for x in (v.result or {}).get("criteria", [])), "Not found", 404)
    check(body.state != "failed" or body.reason, "Return reason required", 422)
    check(body.state != "passed" or body.evidence, "Evidence required", 422)
    last = s.scalar(
        scoped(AcceptanceMark, m)
        .where(AcceptanceMark.version_id == v.id, AcceptanceMark.code == body.code)
        .order_by(AcceptanceMark.ordinal.desc())
    )
    check(body.ordinal == (last.ordinal if last else 0), "Conflict. Please refresh.", 409)
    x = add(
        s,
        m,
        AcceptanceMark,
        version_id=v.id,
        actor_id=m.user_id,
        ordinal=body.ordinal + 1,
        **body.model_dump(exclude={"ordinal", "version_id"}),
    )
    log(s, m, "acceptance-mark", r, version=v.number, mark=x.id, state=body.state)
    s.commit()
    return {"ordinal": x.ordinal}


@router.post("/showcase")
def showcase(s: DB, m: Editor, copy_id: UUID | None = None):
    from ..ai import PROMPT, MockProvider, validate

    check(DEMO and m.demo)
    lock_org(s, m)
    code = "report-access" + ("-" + str(copy_id) if copy_id else "")
    existing = s.scalar(scoped(Scenario, m).where(Scenario.code == code))
    if existing:
        return {"id": existing.requirement_id}
    name = "跨國企業報表權限管理"
    project = name
    if copy_id or s.scalar(scoped(Project, m).where(Project.name == project)):
        project += " · " + uuid()[:8]
    day = today()
    r = insert(
        s,
        m,
        Input(
            title=name,
            project=project,
            customer="澄光零售",
            source="Email",
            original="主管只能下載自己部門的報表。",
            delivery=day + timedelta(days=7),
        ),
    )
    add(s, m, Scenario, code=code, requirement_id=r.id)
    provider = MockProvider()
    inputs = snapshot(s, r)
    result, *_ = provider.generate(inputs)
    validate(result, inputs)
    a = add(
        s,
        m,
        Analysis,
        requirement_id=r.id,
        provider="Mock",
        model=provider.model,
        prompt_version=PROMPT,
        inputs=inputs,
        raw=result.model_dump(),
    )
    r.status = "Pending Clarification"
    r.priority = result.priority.value
    record(s, m, r, "analysis", a.raw, a.id)
    add(
        s,
        m,
        ProjectPlan,
        project_id=r.project_id,
        owner_id=m.id,
        status="active",
        start=day - timedelta(days=7),
        due=r.delivery,
        milestones=[{"title": "部門主管驗收", "due": r.delivery.isoformat(), "done": False}],
    )
    engineer = s.scalar(scoped(Member, m).where(Member.demo.is_(True), Member.role == "Engineer")) or m
    ids = []
    for title, offset, state in [("核對部門與代理名單", -1, "doing"), ("驗證跨部門拒絕下載", 2, "todo")]:
        task = add(
            s,
            m,
            Task,
            requirement_id=r.id,
            creator_id=m.id,
            assignee_id=engineer.id,
            title=title,
            status=state,
            due=day + timedelta(days=offset),
        )
        add(
            s,
            m,
            TaskEvent,
            author_id=m.id,
            task_id=task.id,
            changes={"status": [None, state]},
            comment="權限盤點會議分工",
            revision=task.revision,
        )
        ids.append(task.id)
    add(s, m, Dependency, task_id=ids[1], required_id=ids[0])
    s.commit()
    return {"id": r.id}
