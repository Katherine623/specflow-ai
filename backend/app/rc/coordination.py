"""跨專案交付提醒與專案裁決。只使用本組織的資料，不更改原工作或驗收。"""

from collections import defaultdict
from datetime import date, timedelta
from typing import Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import Field
from sqlalchemy import select

from ..auth import DB, Actor, Editor, check, log
from ..db import Member, Project, User, now
from ..jira_read import today
from ..requests import scoped
from .common import Body, Text, add, get
from .models import ProjectDecision, ProjectPlan

router = APIRouter()


def overlaps(project_tasks, portfolio, plans, day, member_id):
    """以成員 ID、週一和專案 ID 分組。未填預估時才採用原到期日。"""
    monday = day - timedelta(days=day.weekday())
    buckets = defaultdict(list)
    for pid, tasks in project_tasks.items():
        if pid not in portfolio:
            continue
        plan = plans.get(portfolio[pid])
        if plan and plan.status in ("paused", "closed"):
            continue
        for task in tasks:
            target = task.forecast_due or task.due
            if task.status == "done" or not target or not monday <= target < monday + timedelta(days=14):
                continue
            week = target - timedelta(days=target.weekday())
            buckets[week, task.assignee_id].append(
                {
                    "id": task.id,
                    "title": task.title,
                    "project_id": pid,
                    "project": portfolio[pid],
                    "target": target,
                    "due": task.due,
                    "forecast": bool(task.forecast_due),
                    "blocked": task.status == "blocked",
                    "owner": task.owner,
                }
            )
    result = []
    for (week, owner_id), work in sorted(buckets.items()):
        if len({t["project_id"] for t in work}) < 2:
            continue
        work.sort(key=lambda t: (t["target"], t["project"], t["title"], t["id"]))
        result.append(
            {
                "owner_id": owner_id,
                "owner": work[0]["owner"],
                "mine": owner_id == member_id,
                "start": week,
                "end": week + timedelta(days=6),
                "tasks": work,
            }
        )
    return result


class Proposal(Body):
    project_id: UUID
    owner_id: UUID
    question: Text
    impact: Text
    due: date
    options: list[Text] = Field(min_length=2, max_length=4)


class Outcome(Body):
    action: Literal["resolve", "withdraw"]
    choice: int | None = Field(default=None, ge=0, strict=True)
    reason: Text
    revision: int = Field(ge=1, strict=True)


def decision_rows(s, m, day, *, project_id=None, period=None):
    query = scoped(ProjectDecision, m)
    if project_id:
        query = query.where(ProjectDecision.project_id == project_id)
    elif period:
        query = query.where(
            ProjectDecision.closed_at >= period[0], ProjectDecision.closed_at < period[1]
        )
    else:
        query = query.where(ProjectDecision.closed_at.is_(None))
    rows = s.execute(
        query.add_columns(Project.name)
        .join(
            Project,
            (Project.id == ProjectDecision.project_id) & (Project.organization_id == m.organization_id),
        )
        .order_by(
            ProjectDecision.closed_at.desc().nulls_first(), ProjectDecision.due, ProjectDecision.id
        )
    ).all()
    if not rows:
        return []
    names = dict(
        s.execute(
            select(Member.id, User.name).join(User).where(Member.organization_id == m.organization_id)
        ).all()
    )
    result = []
    for row, project in rows:
        pending = row.closed_at is None
        result.append(
            {
                "id": row.id,
                "project_id": row.project_id,
                "project": project,
                "question": row.question,
                "options": row.options,
                "impact": row.impact,
                "requester": names.get(row.requester_id),
                "owner": names.get(row.owner_id),
                "due": row.due,
                "late": pending and row.due < day,
                "mine": row.owner_id == m.id,
                "created_at": row.created_at.isoformat() + "Z",
                "closed_at": row.closed_at.isoformat() + "Z" if row.closed_at else None,
                "closed_by": names.get(row.closed_by),
                "selected": row.options[row.choice] if row.choice is not None else None,
                "reason": row.reason,
                "revision": row.revision,
                "can_resolve": pending and row.owner_id == m.id and m.role in ("PM", "Admin"),
                "can_withdraw": pending
                and (m.role == "Admin" or (m.role == "PM" and row.requester_id == m.id)),
            }
        )
    return result


@router.get("/project-decisions")
def history(project_id: UUID, s: DB, m: Actor):
    project = get(s, m, Project, project_id)
    return decision_rows(s, m, today(), project_id=project.id)


@router.post("/project-decisions")
def propose(body: Proposal, s: DB, m: Editor):
    project = get(s, m, Project, body.project_id)
    owner = get(s, m, Member, body.owner_id, True)
    check(owner.role in ("Admin", "PM"), "Decision owner must be a PM or Admin", 422)
    check(len({o.casefold() for o in body.options}) == len(body.options), "Duplicate option", 422)
    plan = s.scalar(scoped(ProjectPlan, m).where(ProjectPlan.project_id == project.id))
    check(not plan or plan.status != "closed", "Project closed", 409)
    row = add(
        s,
        m,
        ProjectDecision,
        requester_id=m.id,
        **body.model_dump(mode="json", exclude={"due"}),
        due=body.due,
    )
    log(s, m, "request-project-decision", project=project.id, decision=row.id, owner=owner.id)
    s.commit()
    return {"id": row.id, "revision": row.revision}


@router.post("/project-decisions/{decision_id}/outcome")
def conclude(decision_id: UUID, body: Outcome, s: DB, m: Editor):
    row = get(s, m, ProjectDecision, decision_id, True)
    if body.action == "withdraw":
        check(row.requester_id == m.id or m.role == "Admin")
        check(body.choice is None, "Unexpected option", 422)
    else:
        check(row.owner_id == m.id)
        check(body.choice is not None and body.choice < len(row.options), "Invalid option", 422)
    check(row.closed_at is None and body.revision == row.revision, "Conflict. Please refresh.", 409)
    row.choice, row.reason, row.closed_by, row.closed_at = body.choice, body.reason, m.id, now()
    log(
        s,
        m,
        body.action + "-project-decision",
        project=row.project_id,
        decision=row.id,
        choice=body.choice,
    )
    s.commit()
    return {"id": row.id, "revision": row.revision}
