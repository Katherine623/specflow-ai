"""清單與詳情共用的交付投影。版本關聯、篩選、排序在 SQL 執行。"""

from datetime import timedelta
from typing import Literal

from sqlalchemy import and_, case, func, or_, select

from .db import Delivery, Issue, Version
from .jira_read import today

Filter = Literal["all", "unlinked", "progress", "overdue", "testing", "done", "error"]


def projection(oid, rid=None):
    date = today()
    due = Delivery.due_date
    late = and_(due < date, Delivery.stage != "done")
    failed = Delivery.sync_state.in_(["failed", "rate_limited"])
    risk = case(
        (or_(failed, Delivery.stage == "blocked", late), 3),
        (Delivery.stage == "done", 1),
        (or_(due.is_(None), due <= date + timedelta(days=2), Delivery.sync_state == "pending"), 2),
        else_=1,
    )
    q = (
        select(
            Version.requirement_id.label("rid"),
            Version.number.label("jira_version"),
            Issue.id.label("issue_id"),
            Issue.mode.label("jira_mode"),
            func.coalesce(Delivery.key, Issue.key).label("jira_key"),
            func.coalesce(Delivery.url, Issue.url).label("jira_url"),
            Delivery.summary.label("jira_summary"),
            Delivery.status.label("jira_status"),
            Delivery.stage.label("stage"),
            Delivery.category.label("jira_category"),
            Delivery.category_key.label("category_key"),
            Delivery.priority.label("jira_priority"),
            Delivery.resolution.label("resolution"),
            Delivery.assignee.label("assignee"),
            due.label("due_date"),
            Delivery.remote_updated_at.label("jira_updated_at"),
            func.coalesce(Delivery.sync_state, "pending").label("sync_state"),
            Delivery.last_synced_at.label("last_synced_at"),
            Delivery.next_sync_at.label("next_sync_at"),
            Delivery.error_code.label("sync_error"),
            Delivery.retry_after.label("retry_after"),
            Delivery.failures.label("failures"),
            risk.label("risk_score"),
            case((late, True), else_=False).label("late"),
            func.row_number()
            .over(partition_by=Version.requirement_id, order_by=Version.number.desc())
            .label("rank"),
        )
        .select_from(Issue)
        .join(Version, and_(Issue.version_id == Version.id, Version.organization_id == oid))
        .outerjoin(Delivery, and_(Delivery.issue_id == Issue.id, Delivery.organization_id == oid))
        .where(Issue.organization_id == oid, Issue.status == "Jira Created", Issue.key.is_not(None))
    )
    if rid:
        q = q.where(Version.requirement_id == rid)
    return q.subquery()


def serialize(row):
    data = dict(row._mapping)
    data.pop("rank", None)
    data.pop("rid", None)
    data["overdue_days"] = (today() - data["due_date"]).days if data.pop("late", False) else 0
    data["risk"] = {3: "High", 2: "Medium", 1: "Low"}.get(data.pop("risk_score", None))
    return data


def filtered(q, c, choice):
    if choice == "all":
        return q
    return q.where(
        {
            "unlinked": c.issue_id.is_(None),
            "progress": c.stage.in_(["progress", "blocked"]),
            "overdue": c.late.is_(True),
            "testing": c.stage == "testing",
            "done": c.stage == "done",
            "error": c.sync_state.in_(["failed", "rate_limited"]),
        }[choice]
    )
