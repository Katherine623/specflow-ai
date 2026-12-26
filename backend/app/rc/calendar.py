"""私人站只平移仍由初始化程序管理的排程，不重寫版本及驗收歷史。"""

from datetime import timedelta

from sqlalchemy import select

from ..auth import log
from ..db import Audit, Delivery, Issue, Org, Requirement, Version
from ..delivery_bridge import enabled
from ..jira_read import today
from .models import ProjectDecision, ProjectPlan, Raid, Scenario, Task, TaskEvent
from .workday import CASES

EVENT = "workday-calendar"


def refresh(s, m):
    if not enabled() or not m.demo or m.role not in ("PM", "Admin"):
        return 0
    org = s.scalar(
        select(Org)
        .where(Org.id == m.organization_id, Org.slug == "workday", Org.name == "Meridian Works")
        .with_for_update()
    )
    if not org:
        return 0

    def owned(table):
        return select(table).where(table.organization_id == org.id)

    prior = s.scalar(
        owned(Audit).where(Audit.action == EVENT).order_by(Audit.created_at.desc()).limit(1)
    )
    day = today()
    if prior and prior.details["day"] >= day.isoformat():
        return 0
    previous = prior.details["rows"] if prior else {}
    managed = {}
    touched = 0

    def move(row, changes):
        nonlocal touched
        key = row.__tablename__ + "/" + row.id
        before = {k: str(getattr(row, k)) for k in changes}
        if hasattr(row, "revision"):
            before["revision"] = row.revision
        if prior and previous.get(key) != before:
            return
        if not prior and isinstance(row, (Task, ProjectPlan, ProjectDecision)) and row.revision != 1:
            return
        if any(getattr(row, k) != v for k, v in changes.items()):
            for k, v in changes.items():
                setattr(row, k, v)
            touched += 1
        managed[key] = (row, changes)

    rows = s.execute(
        select(Scenario, Requirement)
        .join(Requirement, Scenario.requirement_id == Requirement.id)
        .where(
            Scenario.organization_id == org.id,
            Requirement.organization_id == org.id,
            Scenario.code.in_([f"workday-{i}" for i in range(len(CASES))]),
            Requirement.version == 2,
        )
    ).all()
    if not rows:
        return 0
    plans = {p.project_id: p for p in s.scalars(owned(ProjectPlan))}
    by_req = {}
    for scenario, r in rows:
        case = CASES[int(scenario.code[-1])]
        plan = plans.get(r.project_id)
        if not plan or plan.status != "active":
            continue
        i = int(scenario.code[-1])
        due = day + timedelta(days=case[5])
        if not prior and (
            plan.revision != 1
            or plan.due != r.delivery
            or not plan.start
            or plan.due - plan.start != timedelta(days=case[5] + 17 + i)
        ):
            continue
        by_req[r.id] = (case, r)
        marks = [{**x, "due": due.isoformat()} if not x["done"] else x for x in plan.milestones]
        move(plan, {"start": day - timedelta(days=17 + i), "due": due, "milestones": marks})
        move(r, {"delivery": due})
    initial_events = {
        e.task_id: e.comment for e in s.scalars(owned(TaskEvent).where(TaskEvent.revision == 1))
    }
    for task in s.scalars(owned(Task).where(Task.requirement_id.in_(by_req), Task.status != "done")):
        case, r = by_req[task.requirement_id]
        if task.title in case[7] and initial_events.get(task.id) == case[8]:
            offset = case[4] + 2 * (case[7].index(task.title) - case[3])
            move(task, {"due": day + timedelta(days=offset)})
        elif (
            task.title in ("核對離職停權例外清單", "驗證 CRM 聯絡人去重規則")
            and initial_events.get(task.id) == "兩案共用工程師，先確認資安測試時段。"
            and task.remaining_days == 2
        ):
            monday = day + timedelta(days=7 - day.weekday())
            move(
                task,
                {
                    "due": monday + timedelta(days=int(task.title.startswith("驗證"))),
                    "forecast_due": monday + timedelta(days=1),
                },
            )
    for risk in s.scalars(
        owned(Raid).where(Raid.requirement_id.in_(by_req), Raid.status == "Monitoring")
    ):
        case, r = by_req[risk.requirement_id]
        if risk.title == case[11] and (
            prior or abs((risk.updated_at - risk.created_at).total_seconds()) < 1
        ):
            move(risk, {"due": day + timedelta(days=case[5])})
    for decision in s.scalars(
        owned(ProjectDecision).where(
            ProjectDecision.closed_at.is_(None),
            ProjectDecision.project_id.in_([r.project_id for _, r in by_req.values()]),
            ProjectDecision.question == "Eric 的兩項驗證撞期，是否先完成離職停權？",
        )
    ):
        move(decision, {"due": day})
    for d in s.scalars(
        owned(Delivery)
        .join(Issue, Issue.id == Delivery.issue_id)
        .join(Version, Version.id == Issue.version_id)
        .where(
            Issue.organization_id == org.id,
            Issue.mode == "Mock",
            Version.organization_id == org.id,
            Version.number == 2,
            Version.requirement_id.in_(by_req),
            Delivery.stage != "done",
            Delivery.status == "In Progress",
            Delivery.run_number == 1,
        )
    ):
        move(d, {"due_date": day + timedelta(days=6)})
    s.flush()
    snapshot = {}
    for key, (row, changes) in managed.items():
        snapshot[key] = {k: str(getattr(row, k)) for k in changes}
        if hasattr(row, "revision"):
            snapshot[key]["revision"] = row.revision
    log(s, m, EVENT, day=day.isoformat(), rows=snapshot, changed=touched)
    return touched
