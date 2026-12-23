"""需求交付狀態的唯一定義。

開發、自動測試、SIT、UAT 與交付分別判斷。Jira 完成只代表開發完成，驗收以 UAT 簽核為準。
只有尚未完成的承諾才會逾期。總覽、風險、報表與助手都由這裡取得同一個答案，
未啟用 Jira 的工作區依關聯任務判斷開發進度。
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from sqlalchemy import select

from ..jira_read import today
from ..requests import scoped
from .models import Dependency, Task


@dataclass(frozen=True)
class State:
    due: date | None
    late: bool
    developed: bool
    accepted: bool
    awaiting: bool
    blocked: bool
    waiting: bool
    in_progress: bool
    complete: bool
    active: tuple = ()


def derive(row, tasks=(), day=None, waiting=frozenset()):
    """row 是目前版本的任一追溯列，需求層欄位在各驗收條件列相同。tasks 為關聯任務。"""
    day = day or today()
    active = tuple(t for t in tasks if t.status != "done")
    ticket = row["stage"]
    accepted = row["uat"] == "Passed"
    # 有工單時以工單完成為準；未建單時依關聯任務計算，沒有任務就沒有可判斷的開發單位。
    developed = (ticket == "done" or (not row["jira"] and bool(tasks))) and not active
    dates = [t.due for t in active if t.due]
    if row["due"] and not developed and not accepted:
        dates.append(row["due"])
    due = min(dates, default=None)
    held = any(t.id in waiting for t in active)
    return State(
        due=due,
        late=bool(due and due < day),
        developed=developed,
        accepted=accepted,
        awaiting=not accepted
        and (developed or row["sit"] == "Passed" or row["uat"] in ("Stale", "Failed", "Rejected")),
        blocked=ticket == "blocked" or held or any(t.status == "blocked" for t in active),
        waiting=held,
        in_progress=ticket in ("progress", "testing") or any(t.status == "doing" for t in active),
        complete=accepted and not active,
        active=active,
    )


def waiting_tasks(s, m):
    """仍有未完成前置工作的任務。"""
    unfinished = select(Task.id).where(Task.organization_id == m.organization_id, Task.status != "done")
    return set(
        s.scalars(
            scoped(Dependency, m)
            .with_only_columns(Dependency.task_id)
            .where(Dependency.required_id.in_(unfinished))
        )
    )


def states(s, m, rows, day=None):
    """依追溯列計算各需求狀態，只讀取這些需求的關聯任務。"""
    reqs = {x["rid"]: x for x in rows}
    if not reqs:
        return {}
    linked = defaultdict(list)
    for task in s.execute(
        select(Task.id, Task.requirement_id, Task.status, Task.due).where(
            Task.organization_id == m.organization_id, Task.requirement_id.in_(reqs)
        )
    ):
        linked[task.requirement_id].append(task)
    waiting = waiting_tasks(s, m)
    day = day or today()
    return {rid: derive(x, linked[rid], day, waiting) for rid, x in reqs.items()}
