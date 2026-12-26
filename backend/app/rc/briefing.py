"""TPM 工作總覽。沿用現行版本的驗收證據，依需求去重後才計算進度。"""

from collections import defaultdict
from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter
from pydantic import Field
from sqlalchemy import select

from ..auth import DB, Actor, check
from ..db import Approval, Member, Org, Project, User, Version, env, now
from ..jira_read import today
from ..requests import scoped
from .common import Body, get
from .coordination import decision_rows, overlaps
from .delay import impact
from .models import ChangeChoice, Dependency, Document, ProjectPlan, Task, TaskEvent
from .readiness import evaluate
from .risk import risks
from .state import derive
from .trace import matrix

router = APIRouter()

ACTIONS = {
    "decision": ("確認決策", "Review decision"),
    "blocked": ("排除阻礙", "Resolve blocker"),
    "late": ("確認新交期", "Review deadline"),
    "clarify": ("確認客戶需求", "Clarify request"),
    "review": ("審核需求", "Review request"),
    "accept": ("安排驗收", "Plan acceptance"),
    "retest": ("確認驗收缺口", "Review acceptance gaps"),
    "risk": ("處理風險", "Review risk"),
    "sync": ("檢查同步", "Check sync"),
    "develop": ("追蹤進度", "Follow up"),
    "task": ("更新任務", "Update task"),
    "scope": ("檢視需求", "Check scope"),
    "plan": ("安排開發", "Plan work"),
    "complete": ("查看驗收紀錄", "View acceptance"),
}


def daily_items(brief, rid=None, project=None, mine=False, decisions_only=False):
    """待決策與需求審核分開計數。今日優先事項先列出已到期的決策。"""
    from urllib.parse import urlencode

    def visible(row):
        return (not project or row["project"] == project) and (not mine or row["mine"])

    work = [
        x
        for x in brief["items"]
        if not decisions_only
        and visible(x)
        and (not rid or x["id"] == str(rid))
        and x["action"] != "complete"
        and (
            x["late"]
            or x["today"]
            or x["blocked"]
            or x["risk"] == "High"
            or x["confirm"]
            or x["accept"]
            or (x["mine"] and x["action"] == "task" and not x["due"])
        )
    ]
    if rid:
        return work
    decisions = []
    for row in brief["decisions"]:
        if not visible(row):
            continue
        if not decisions_only and row["due"] > brief["today"] and (decisions or work):
            continue
        query = urlencode({"project": row["project"], "view": "governance", "decision": row["id"]})
        decisions.append(
            {
                "id": row["id"],
                "project": row["project"],
                "title": row["question"],
                "owner": row["owner"],
                "due": row["due"],
                "late": row["late"],
                "action": "decision",
                "url": "/projects?" + query,
            }
        )
    return decisions + work


def task_rows(s, m):
    oid = m.organization_id
    return s.execute(
        select(
            Task.id,
            Task.title,
            Task.project_id,
            Task.updated_at,
            Task.requirement_id,
            Task.due,
            Task.forecast_due,
            Task.remaining_days,
            Task.status,
            Task.priority,
            Task.assignee_id,
            User.name.label("owner"),
        )
        .join(Member, (Member.id == Task.assignee_id) & (Member.organization_id == oid))
        .join(User, User.id == Member.user_id)
        .where(Task.organization_id == oid)
        .order_by(Task.due.asc().nulls_last(), Task.created_at)
    ).all()


def priority(x):
    return (
        not x["late"],
        not x["blocked"],
        x["risk"] != "High",
        not x["today"],
        not x["mine"],
        not x["confirm"],
        not x["accept"],
        x["due"] or datetime.max.date(),
        x["title"],
    )


def summarize(s, m):
    day = today()
    rows = matrix(s, m)
    reqs = {}
    for row in rows:
        entry = reqs.setdefault(row["rid"], {**row, "gaps": set()})
        entry["gaps"].update(row["gaps"])
    jira_on = s.get(Org, m.organization_id).jira_enabled
    tasks = defaultdict(list)
    records = task_rows(s, m)
    open_ids = {t.id for t in records if t.status != "done"}
    dependencies = defaultdict(set)
    for d in s.scalars(scoped(Dependency, m)):
        if d.required_id in open_ids:
            dependencies[d.task_id].add(d.required_id)
    waiting = set(dependencies)
    blockers = {}
    blocked_ids = [t.id for t in records if t.status == "blocked"]
    if blocked_ids:
        for event in s.scalars(
            scoped(TaskEvent, m)
            .where(TaskEvent.task_id.in_(blocked_ids))
            .order_by(TaskEvent.revision.desc())
        ):
            if event.changes.get("status", [None, None])[-1] == "blocked":
                blockers.setdefault(event.task_id, event.comment)
    project_tasks = defaultdict(list)
    project_rows = defaultdict(list)
    for row in rows:
        project_rows[row["project_id"]].append(row)
    portfolio = {p.id: p.name for p in s.scalars(scoped(Project, m))}
    plans = {
        portfolio[p.project_id]: p
        for p in s.scalars(scoped(ProjectPlan, m))
        if p.project_id in portfolio
    }
    names = dict(
        s.execute(
            select(Member.id, User.name)
            .join(User)
            .where(Member.organization_id == m.organization_id, Member.role != "Viewer")
        ).all()
    )
    for task in records:
        if task.requirement_id is None or task.requirement_id in reqs:
            tasks[task.requirement_id].append(task)
            pid = reqs[task.requirement_id]["project_id"] if task.requirement_id else task.project_id
            project_tasks[pid].append(task)
    status = {rid: derive(x, tasks[rid], day, waiting) for rid, x in reqs.items()}
    signals = defaultdict(list)
    for risk in risks(s, m, rows, states=status)["items"] if rows else []:
        signals[risk["requirement_id"]].append(risk)
    items = []
    earliest = {}
    for rid, x in reqs.items():
        linked = tasks[rid]
        st = status[rid]
        active = list(st.active)
        ticket = x["stage"]
        passed = st.accepted
        blocked = st.blocked
        done = st.developed
        due = st.due
        late = st.late
        verify = x["status"] in ("Pending Clarification", "Pending Review", "Jira Unknown")
        in_progress = st.in_progress
        accept = st.awaiting
        # 自動風險與這裡共用 state.derive，逾期與待驗收訊號不需再另外過濾。
        signal = signals[rid][0] if signals[rid] else None
        risk = "High" if late or blocked else signal["severity"] if signal else "Low"
        reason = "blocked" if blocked else "overdue" if late else signal["title"] if signal else ""
        alerts = []
        if st.waiting:
            alerts.append("dependency")
        if due and day <= due <= day + timedelta(days=3):
            alerts.append("soon")
        if not done and not passed and x["updated"] < now() - timedelta(days=7):
            alerts.append("inactive")
        if x["jira"] and not x["assignee"] and not done:
            alerts.append("owner")
        # 停用 Jira 後不再同步，保留最後狀態但不提示資料過期。
        if jira_on and x["jira"] and (not x["synced"] or x["synced"] < now() - timedelta(days=1)):
            alerts.append("outdated")
        if "revalidate" in x["gaps"]:
            alerts.append("changed")
        if verify:
            alerts.append("waiting")
        if accept:
            alerts.append("accept")
        if late:
            alerts.append("late")
        if blocked:
            alerts.append("blocked")
        if "sync_error" in x["gaps"]:
            alerts.append("sync")
        if alerts and risk == "Low":
            risk = "Medium"
        base = "/requirements/" + rid
        earliest[rid] = due
        impeded = [t for t in active if t.status == "blocked" or t.id in waiting]
        # 今天或已到期的工作優先。同日有多件工作時先處理受阻的那一件。
        due_task = next((t for t in impeded + active if t.due and t.due == due), None)
        if late or due == day:
            task = due_task
        else:
            task = impeded[0] if impeded else due_task
        task_blocked = task in impeded if task else ticket == "blocked"
        delivery = base + "?tab=delivery" if x["jira"] else base
        target = "/tasks?task=" + task.id if task else delivery
        if task_blocked or late:
            action, url = ("blocked" if task_blocked else "late"), target
        elif blocked and task:
            action, url = "task", target
        elif blocked:
            action, url = "blocked", delivery
        elif verify:
            action, url = (
                {"Pending Clarification": "clarify", "Pending Review": "review", "Jira Unknown": "sync"}[
                    x["status"]
                ],
                base,
            )
        elif "sync_error" in x["gaps"]:
            action, url = "sync", delivery
        elif risk == "High" and reason != "delayed_uat":
            action, url = "risk", "/risks?rid=" + rid
        elif accept:
            action, url = ("accept" if x["uat"] == "Pending" else "retest"), "/uat?rid=" + rid
        elif passed and not active:
            action, url = "complete", "/uat?rid=" + rid
        elif active and (not due or due_task):
            task = task or active[0]
            action, url = "task", "/tasks?task=" + task.id
        elif x["jira"]:
            action, url = "develop", delivery
        elif x["status"] == "Approved":
            action, url = "plan", "/tasks?rid=" + rid
        else:
            action, url = "scope", base
        if not url.startswith("/tasks?task="):
            task = None
        items.append(
            {
                "id": rid,
                "number": x["number"],
                "title": x["title"],
                "project": x["project"],
                "owner": task.owner if task else x["owner"],
                "request_owner": x["owner"],
                "engineer": x["assignee"],
                "next_task": task.title if task else None,
                "alerts": alerts,
                **{
                    k: x[k]
                    for k in (
                        "jira",
                        "jira_sample",
                        "github_sample",
                        "issue_id",
                        "stage",
                        "jira_status",
                        "synced",
                        "prs",
                        "commits",
                        "development",
                        "ci",
                        "sit",
                        "demo",
                    )
                    if k in x
                },
                "sync_failed": "sync_error" in x["gaps"],
                "evidence_checks": [
                    code
                    for code, required in (
                        ("sync", bool({"sync_error", "github_sync_error"} & x["gaps"])),
                        ("commit", bool(x["jira"] and "missing_code" in x["gaps"])),
                        ("ci", "ci_failed" in x["gaps"]),
                        ("tests", bool({"failed", "report_failed", "defect"} & x["gaps"])),
                        ("stale", "stale" in x["gaps"]),
                        ("acceptance", ticket == "done" and not passed),
                    )
                    if required
                ],
                "version": x["version"],
                "source_checks": [
                    key
                    for key in ("sync_error", "github_sync_error", "github_stale", "jira_stale")
                    if key in x["gaps"]
                    or (key == "jira_stale" and "outdated" in alerts and "sync_error" not in x["gaps"])
                ],
                "status": x["status"],
                "mine": m.user_id == x["owner_id"] or any(t.assignee_id == m.id for t in active),
                "due": task.due if task else due,
                "today": due == day,
                "late": late,
                "blocked": blocked,
                "confirm": verify,
                "progress": in_progress,
                "accept": accept,
                "done": done,
                "uat": x["uat"],
                "action": action,
                "url": url,
                "risk": risk,
                "reason": reason,
                "units": len(linked) if not x["jira"] and linked else 1 if x["jira"] else 0,
                "finished": sum(t.status == "done" for t in linked) if not x["jira"] else int(done),
            }
        )
    for t in tasks[None]:
        if t.status == "done":
            continue
        late = bool(t.due and t.due < day)
        blocked = t.status == "blocked" or t.id in waiting
        items.append(
            {
                "id": t.id,
                "number": None,
                "title": t.title,
                "project": portfolio.get(t.project_id),
                "units": 1,
                "finished": 0,
                "alerts": [
                    k
                    for k, flag in (
                        ("dependency", t.id in waiting),
                        ("soon", t.due and day <= t.due <= day + timedelta(days=3)),
                        ("inactive", t.updated_at < now() - timedelta(days=7)),
                        ("late", late),
                        ("blocked", blocked),
                    )
                    if flag
                ],
                "owner": t.owner,
                "engineer": None,
                "mine": t.assignee_id == m.id,
                "due": t.due,
                "today": t.due == day,
                "late": late,
                "blocked": blocked,
                "confirm": False,
                "progress": t.status == "doing",
                "accept": False,
                "done": False,
                "uat": None,
                "status": t.status,
                "action": "blocked" if blocked else "late" if late else "task",
                "url": "/tasks?task=" + t.id,
                "risk": "High" if blocked or late else "Medium" if t.priority == "urgent" else "Low",
                "reason": "blocked" if blocked else "overdue" if late else "",
            }
        )
    items.sort(key=priority)
    projects = defaultdict(list)
    for x in items:
        if x["project"]:
            projects[x["project"]].append(x)
    closed = defaultdict(int)
    for task in tasks[None]:
        if task.status == "done":
            closed[portfolio.get(task.project_id)] += 1
    for name in portfolio.values():
        projects.setdefault(name, [])
    groups = []
    # 只帶入自己擁有且明確關聯的本機會議，外部文件仍由原授權流程讀取。
    decisions = {}
    for meta in s.scalars(
        select(Document.metadata_json)
        .where(
            Document.organization_id == m.organization_id,
            Document.kind == "Meeting",
            Document.active.is_(True),
            Document.owner_id == m.user_id,
            Document.mode.in_(("Manual", "Mock")),
        )
        .order_by(Document.created_at.desc())
    ):
        if meta.get("project_id") in portfolio and meta.get("decision"):
            decisions.setdefault(meta["project_id"], meta["decision"])
    changes = {}
    for rid, proposal, reason_text in s.execute(
        select(Version.requirement_id, ChangeChoice.proposal, ChangeChoice.reason)
        .join(Version, Version.id == ChangeChoice.version_id)
        .where(
            ChangeChoice.organization_id == m.organization_id,
            Version.organization_id == m.organization_id,
        )
        .order_by(ChangeChoice.created_at.desc())
    ):
        if rid in reqs:
            changes.setdefault(
                reqs[rid]["project"], {"rid": rid, "proposal": proposal, "reason": reason_text}
            )
    project_ids = {name: pid for pid, name in portfolio.items()}
    for name, entries in projects.items():
        p = plans.get(name)
        lead = entries[0] if entries else {"action": "plan", "url": "/tasks", "reason": ""}
        milestones = p.milestones if p else []
        upcoming = next((x for x in milestones if not x["done"]), None)
        owner = names.get(p.owner_id) if p else None
        late = bool(
            p
            and p.status != "closed"
            and ((p.due and p.due < day) or (upcoming and upcoming["due"] < day.isoformat()))
        )
        pid = project_ids[name]
        delay = impact(project_tasks[pid], dependencies, p, day, blockers)
        at_risk = late or (delay and delay["days"] != 0)
        level = max(
            [x["risk"] for x in entries] + ["High" if at_risk else "Medium" if not owner else "Low"],
            key=["Low", "Medium", "High"].index,
        )
        accepted = sum(x["uat"] == "Passed" for x in entries)
        groups.append(
            {
                "name": name,
                "owners": [owner] if owner else [],
                "project_id": pid,
                "delay": delay,
                "readiness": evaluate(project_rows[pid], project_tasks[pid], p, owner),
                "decision": decisions.get(project_ids[name]),
                "change": changes.get(name),
                "customers": sorted({reqs[x["id"]]["customer"] for x in entries if x["number"]}),
                "revision": p.revision if p else 0,
                "owner_id": p.owner_id if p else None,
                "milestones": milestones,
                "rollback_confirmed": bool(p.rollback_confirmed) if p else False,
                "upcoming": upcoming,
                "start": p.start if p else None,
                "status": p.status if p else "planned",
                "due": p.due if p else None,
                "late": late,
                "nearest": min(
                    (d for x in entries if (d := earliest.get(x["id"], x["due"]))),
                    default=None,
                ),
                "finished": closed[name] + sum(x["finished"] for x in entries),
                "units": closed[name] + sum(x["units"] for x in entries),
                "risk": level,
                "accepted": accepted,
                "total": sum(bool(x["number"]) for x in entries),
                "waiting": sum(x["accept"] for x in entries),
                "action": lead["action"],
                "url": lead["url"],
                "reason": "overdue" if late else lead["reason"] or ("owner" if not owner else ""),
            }
        )
    return {
        "generated": now().isoformat() + "Z",
        "decisions": decision_rows(s, m, day),
        "overlaps": overlaps(project_tasks, portfolio, plans, day, m.id),
        "today": day,
        "items": items,
        "projects": groups,
        "count": len(reqs),
        "completed": sum(t.status == "done" for v in tasks.values() for t in v),
    }


@router.get("/briefing")
def briefing(s: DB, m: Actor):
    return summarize(s, m)


class Batch(Body):
    project_id: UUID
    requirements: list[UUID] = Field(min_length=1, max_length=200)


@router.post("/briefing/release-preview")
def preview_batch(body: Batch, s: DB, m: Actor):
    """唯讀試算。不提供發布憑證，正式發布仍由 quality.project_gate 核對整案。"""
    project = get(s, m, Project, body.project_id)
    selected = {str(x) for x in body.requirements}
    check(len(selected) == len(body.requirements), "Duplicate request", 422)
    rows = [x for x in matrix(s, m) if x["project_id"] == project.id]
    scope = [x for x in rows if x["rid"] in selected]
    # 每項驗收條件各有一列。只在計算需求筆數時去重，保留每列的檢查。
    check({x["rid"] for x in scope} == selected, "Not found", 404)
    plan = s.scalar(scoped(ProjectPlan, m).where(ProjectPlan.project_id == project.id))
    owner = plan and s.scalar(
        select(User.name)
        .join(Member, Member.user_id == User.id)
        .where(
            Member.organization_id == m.organization_id,
            Member.id == plan.owner_id,
            Member.role != "Viewer",
        )
    )
    project_rids = {x["rid"] for x in rows}
    work = {
        x.id: x
        for x in task_rows(s, m)
        if (x.requirement_id in project_rids if x.requirement_id else x.project_id == project.id)
    }
    shared = {i for i, t in work.items() if not t.requirement_id}
    included = shared | {i for i, t in work.items() if t.requirement_id in selected}
    required = defaultdict(set)
    for edge in s.scalars(scoped(Dependency, m)):
        if edge.task_id in work:
            required[edge.task_id].add(edge.required_id)
    pending = list(included)
    visited = set()
    while pending:
        tid = pending.pop()
        if tid in visited:
            continue
        check(tid in work, "Check task dependencies", 409)
        visited.add(tid)
        pending.extend(required[tid])
    gate = evaluate(scope, [t for i, t in work.items() if i in visited], plan, owner)
    return {
        "checks": gate["checks"],
        "selected": len(selected),
        "excluded": len(project_rids - selected),
        "shared": len(shared),
        "prerequisites": [
            {"id": i, "title": t.title, "done": t.status == "done"}
            for i, t in work.items()
            if i in visited and i not in included
        ],
    }


@router.get("/briefing/weekly")
def weekly(s: DB, m: Actor, project: str = "", start: date | None = None, end: date | None = None):
    return report(s, m, project, start, end)


def report(s, m, project, start, end, *, facts=False):
    data = summarize(s, m)
    check(not project or any(p["name"] == project for p in data["projects"]), "Not found", 404)
    day = end or data["today"]
    check(date.min + timedelta(days=7) <= day <= data["today"], "Check dates", 422)
    start = start or day - timedelta(days=6)
    check(start <= day and (day - start).days <= 366, "Check dates", 422)
    zone = ZoneInfo(env("JIRA_TIMEZONE", "Asia/Taipei"))
    since = datetime.combine(start, time.min, zone).astimezone(UTC).replace(tzinfo=None)
    until = (
        datetime.combine(day + timedelta(days=1), time.min, zone).astimezone(UTC).replace(tzinfo=None)
    )
    projects = [p for p in data["projects"] if not project or project == p["name"]]
    items = [x for x in data["items"] if not project or x["project"] == project]
    pending = [d for d in data["decisions"] if not project or d["project"] == project]
    outcomes = [
        d
        for d in decision_rows(s, m, data["today"], period=(since, until))
        if not project or d["project"] == project
    ]
    ids = {x["id"] for x in items if x["number"]}
    versions = s.execute(
        scoped(Version, m)
        .with_only_columns(Version.requirement_id, Version.action)
        .where(Version.created_at >= since, Version.created_at < until, Version.requirement_id.in_(ids))
    ).all()
    new = len({rid for rid, a in versions if a == "create"})
    changed = len({rid for rid, a in versions if a in ("edit", "revise")})
    approvals = len(
        set(
            s.scalars(
                select(Version.requirement_id)
                .join(Approval, Approval.version_id == Version.id)
                .where(
                    Approval.organization_id == m.organization_id,
                    Version.organization_id == m.organization_id,
                    Approval.created_at >= since,
                    Approval.created_at < until,
                    Approval.decision == "Approved",
                    Version.requirement_id.in_(ids),
                )
            )
        )
    )
    q = (
        select(TaskEvent.task_id, TaskEvent.changes, Task.title)
        .join(Task, Task.id == TaskEvent.task_id)
        .where(
            Task.organization_id == m.organization_id,
            TaskEvent.organization_id == m.organization_id,
            TaskEvent.created_at >= since,
            TaskEvent.created_at < until,
        )
    )
    if project:
        q = q.where(
            Task.requirement_id.in_(ids) | Task.project_id.in_([p["project_id"] for p in projects])
        )
    completed_work = {
        tid: title for tid, c, title in s.execute(q) if c.get("status", [None])[-1] == "done"
    }
    completed = len(completed_work)
    high = [
        p["name"]
        for p in data["projects"]
        if p["risk"] == "High" and (not project or project == p["name"])
    ]
    overdue = sum(x["late"] for x in items)
    waiting = sum(x["accept"] for x in items)
    milestones = [
        p["name"] + " · " + k["title"] + " · " + k["due"]
        for p in projects
        for k in p["milestones"]
        if not k["done"]
    ]
    pending_acceptance = [x for x in items if x["accept"]]
    actions = [x for x in items if x["action"] != "complete"][:5]

    if facts:
        check(items or completed or projects, "No report data", 422)
        return {
            "project": project or "All",
            "from": start,
            "to": day,
            "new": new,
            "revised": changed,
            "approved": approvals,
            "completed_tasks": completed,
            "completed_examples": sorted(completed_work.values())[:8],
            "currently_overdue": overdue,
            "awaiting_acceptance": waiting,
            "high_risk": high[:8],
            "milestones": milestones[:5],
            "pending_decisions": len(pending),
            "closed_decisions": len(outcomes),
            "sources_to_verify": sum(bool(x.get("source_checks")) for x in items),
            "next": [{"title": x["title"], "action": x["action"], "due": x["due"]} for x in actions],
        }

    def render(en):
        title = project or ("All projects" if en else "全部專案")
        intro = f"Weekly progress · {title}" if en else f"專案週報 · {title}"
        results = (
            f"New requests: {new} · Revised: {changed} · Approved: {approvals} · Completed tasks: {completed}"
            if en
            else f"本週新增 {new} 筆需求、修改 {changed} 筆、核准 {approvals} 筆，完成 {completed} 項任務。"
        )
        status = (
            f"Currently overdue: {overdue}. Awaiting acceptance: {waiting}."
            if en
            else f"目前 {overdue} 項逾期，{waiting} 筆待驗收。"
        )
        risk = ("High-risk projects · " if en else "高風險專案 · ") + (
            (", " if en else "、").join(high) or ("None flagged" if en else "未發現")
        )
        lines = [
            intro,
            f"{start} – {day}",
            "",
            "Executive summary" if en else "管理摘要",
            results,
            ("Completed tasks · " if en else "期間完成任務 · ") + str(completed),
            *["- " + title for title in sorted(completed_work.values())],
            "",
            ("Current snapshot · " if en else "目前狀態 · ") + str(data["today"]),
            status,
            *[
                ("- Awaiting acceptance · " if en else "- 待驗收 · ")
                + f"{item['project']} · REQ-{item['number']:04} {item['title']} · "
                + ("Request owner " if en else "需求負責人 ")
                + (item["request_owner"] or ("Unassigned" if en else "待指派"))
                for item in pending_acceptance
            ],
            ("In progress · " if en else "開發中 · ")
            + (", ".join(x["title"] for x in items if x["progress"]) or "—"),
            ("Upcoming milestones · " if en else "接下來的里程碑 · ") + (", ".join(milestones) or "—"),
            risk,
            ("Needs follow-up · " if en else "待追蹤 · ")
            + (", ".join(x["title"] for x in items if x["confirm"] or x["blocked"]) or "—"),
            ("Decisions required · " if en else "待決策 · ") + str(len(pending)),
        ]
        for d in pending:
            late = ("Overdue · " if en else "已逾期 · ") if d["late"] else ""
            lines.append(
                f"- {late}{d['project']} · {d['question']} · {d['owner']} · {d['due']}\n"
                + ("  Options · " if en else "  方案 · ")
                + " / ".join(d["options"])
                + ("\n  If delayed · " if en else "\n  逾期影響 · ")
                + d["impact"]
            )
        if not project and data["overlaps"]:
            lines.append("Cross-project dates to check" if en else "需協調的跨案交期")
            for group in data["overlaps"]:
                work = " / ".join(
                    f"{x['project']} · {x['title']} ({x['target']})" for x in group["tasks"]
                )
                lines.append(f"- {group['owner']} · {work}")
        uncertain = [x for x in items if x.get("source_checks")]
        if uncertain:
            lines.append("Verify before reporting" if en else "回報前請核對來源")
            for x in uncertain:
                sources = []
                for key in x["source_checks"]:
                    source = "GitHub" if key.startswith("github") else "Jira"
                    state = (
                        ("Sync failed" if en else "同步異常")
                        if "error" in key
                        else ("Needs refresh" if en else "資料待更新")
                    )
                    sources.append(source + " · " + state)
                lines.append(f"- {x['project']} · {x['title']} · " + " / ".join(sources))
        if outcomes:
            lines.append("Decisions closed in this period" if en else "期間決策結果")
            for d in outcomes:
                result = d["selected"] or ("Withdrawn" if en else "已撤回")
                closed = datetime.fromisoformat(d["closed_at"]).astimezone(zone).date()
                lines.append(
                    f"- {closed} · {d['project']} · {d['question']} · {result} · {d['closed_by']} · {d['reason']}"
                )
        lines.extend(["", "Next week's priorities" if en else "下週優先行動"])
        for d in pending[:5]:
            lines.append(
                ("- Decide · " if en else "- 確認方案 · ")
                + f"{d['question']} · {d['owner']} · {d['due']}"
            )
        for item in actions:
            label = ACTIONS[item["action"]][int(en)]
            number = f"REQ-{item['number']:04} " if item["number"] else ""
            lines.append(
                f"- {label} · {number}{item['title']} · {item['owner']}"
                + (f" · {item['due']}" if item["due"] else "")
            )
        if not actions and not pending:
            lines.append("No outstanding items." if en else "目前無待處理項目。")
        lines.append(
            (
                "Sources · Request versions, approvals, project decisions, milestones and task history"
                if en
                else "來源 · 需求版本、核准紀錄、專案決策、里程碑及任務歷程"
            )
            + " · "
            + data["generated"]
        )
        return "\n".join(lines)

    return {
        "zh": render(False),
        "en": render(True),
        "from": start,
        "to": day,
        "has_data": bool(items or completed or projects),
    }
