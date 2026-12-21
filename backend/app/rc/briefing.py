"""TPM 工作總覽。沿用現行版本的驗收證據，依需求去重後才計算進度。"""

from collections import defaultdict
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter
from sqlalchemy import select

from ..auth import DB, Actor, check
from ..db import Approval, Member, Project, User, Version, env, now
from ..jira_read import today
from ..requests import scoped
from .delay import impact
from .models import ChangeChoice, Dependency, Document, ProjectPlan, Task, TaskEvent
from .readiness import evaluate
from .risk import risks
from .trace import matrix

router = APIRouter()

ACTIONS = {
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
    reqs = {x["rid"]: x for x in rows}
    signals = defaultdict(list)
    for risk in risks(s, m, rows)["items"] if rows else []:
        signals[risk["requirement_id"]].append(risk)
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
    items = []
    for rid, x in reqs.items():
        linked = tasks[rid]
        active = [t for t in linked if t.status != "done"]
        ticket = x["stage"]
        passed = x["uat"] == "Passed"
        blocked = ticket == "blocked" or any(t.status == "blocked" or t.id in waiting for t in active)
        done = (ticket == "done" or (not x["jira"] and bool(linked))) and not active
        dates = [t.due for t in active if t.due]
        if x["due"] and not done and not passed:
            dates.append(x["due"])
        due = min(dates, default=None)
        late = bool(due and due < day)
        verify = x["status"] in ("Pending Clarification", "Pending Review", "Jira Unknown")
        in_progress = ticket in ("progress", "testing") or any(t.status == "doing" for t in active)
        accept = not passed and (
            done or x["sit"] == "Passed" or x["uat"] in ("Stale", "Failed", "Rejected")
        )
        signal = next(
            (
                k
                for k in signals[rid]
                if not (
                    k["automatic"]
                    and (
                        (k["title"] == "overdue" and not late)
                        or (k["title"] == "delayed_uat" and not accept)
                    )
                )
            ),
            None,
        )
        risk = "High" if late or blocked else signal["severity"] if signal else "Low"
        reason = "blocked" if blocked else "overdue" if late else signal["title"] if signal else ""
        alerts = []
        if any(t.id in waiting for t in active):
            alerts.append("dependency")
        if due and day <= due <= day + timedelta(days=3):
            alerts.append("soon")
        if not done and not passed and x["updated"] < now() - timedelta(days=7):
            alerts.append("inactive")
        if x["jira"] and not x["assignee"] and not done:
            alerts.append("owner")
        if x["jira"] and (not x["synced"] or x["synced"] < now() - timedelta(days=1)):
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
        task = next((t for t in active if t.status == "blocked"), None)
        if not task:
            task = next((t for t in active if t.due and t.due == due), None)
        if not task and blocked:
            task = next((t for t in active if t.id in waiting), None)
        delivery = base + "?tab=delivery" if x["jira"] else base
        target = "/tasks?task=" + task.id if task else delivery
        if blocked or late:
            action, url = ("blocked" if blocked else "late"), target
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
        elif active:
            action, url = "task", "/tasks?task=" + active[0].id
        elif x["jira"]:
            action, url = "develop", delivery
        elif x["status"] == "Approved":
            action, url = "plan", "/tasks?rid=" + rid
        else:
            action, url = "scope", base
        items.append(
            {
                "id": rid,
                "number": x["number"],
                "title": x["title"],
                "project": x["project"],
                "owner": task.owner if task else x["owner"],
                "engineer": x["assignee"],
                "next_task": task.title if task else None,
                "alerts": alerts,
                **{
                    k: x[k]
                    for k in (
                        "jira",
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
                "status": x["status"],
                "mine": m.user_id == x["owner_id"] or any(t.assignee_id == m.id for t in active),
                "due": due,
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
                "nearest": min((x["due"] for x in entries if x["due"]), default=None),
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
        "today": day,
        "items": items,
        "projects": groups,
        "count": len(reqs),
        "completed": sum(t.status == "done" for v in tasks.values() for t in v),
    }


@router.get("/briefing")
def briefing(s: DB, m: Actor):
    return summarize(s, m)


@router.get("/briefing/weekly")
def weekly(s: DB, m: Actor, project: str = "", start: date | None = None, end: date | None = None):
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
    actions = [x for x in items if x["action"] != "complete"][:5]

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
            ("In progress · " if en else "開發中 · ")
            + (", ".join(x["title"] for x in items if x["progress"]) or "—"),
            ("Upcoming milestones · " if en else "接下來的里程碑 · ") + (", ".join(milestones) or "—"),
            risk,
            ("Decisions required · " if en else "待決策 · ")
            + (", ".join(x["title"] for x in items if x["confirm"] or x["blocked"]) or "—"),
            "",
            "Next week's priorities" if en else "下週優先行動",
        ]
        for item in actions:
            label = ACTIONS[item["action"]][int(en)]
            number = f"REQ-{item['number']:04} " if item["number"] else ""
            lines.append(
                f"- {label} · {number}{item['title']} · {item['owner']}"
                + (f" · {item['due']}" if item["due"] else "")
            )
        if not actions:
            lines.append("No outstanding items." if en else "目前無待處理項目。")
        lines.append(
            (
                "Sources · Request versions, approvals, project milestones and task history"
                if en
                else "來源 · 需求版本、核准紀錄、專案里程碑及任務歷程"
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
