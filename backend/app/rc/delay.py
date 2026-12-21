"""以工作日曆日期推算最早可行日，平行前置工作取最晚完成日。"""

from collections import defaultdict, deque
from datetime import date, timedelta

ADVICE = {
    "confirm": (
        "向負責人確認完成日，補齊受影響工作的剩餘工期。",
        "Confirm the forecast and remaining time with each owner.",
    ),
    "unblock": (
        "請負責人說明解除條件，協調工程師支援。",
        "Agree on an unblock condition and arrange engineering support.",
    ),
    "notify": (
        "向受影響團隊說明交期變化，與客戶確認可接受的順序。",
        "Review the date change with affected teams and agree on priorities with the customer.",
    ),
    "parallel": (
        "確認哪些後續工作可先用測試資料平行進行。",
        "Identify downstream work that can start with test data.",
    ),
    "cycle": (
        "與負責人核對前置工作，先解除循環相依。",
        "Review prerequisites and remove the dependency cycle.",
    ),
    "buffer": (
        "保留剩餘緩衝，於下一個里程碑確認進度。",
        "Protect remaining slack and review progress at the next milestone.",
    ),
}


def impact(tasks, dependencies, plan, today, blockers):
    active = {t.id: t for t in tasks if t.status != "done"}
    due = plan.due if plan else None
    milestones = [
        x for x in (plan.milestones if plan else []) if not x["done"] and x["due"] < today.isoformat()
    ]
    late_plan = bool(plan and plan.status != "closed" and due and due < today)
    parents = {k: set(dependencies.get(k, ())).intersection(active) for k in active}
    children = defaultdict(list)
    pending = {}
    for k, ids in parents.items():
        pending[k] = len(ids)
        for parent in ids:
            children[parent].append(k)
    queue = deque(k for k in pending if not pending[k])
    finish, affected, roots = {}, {}, []
    uncertain = bool(milestones)
    parallel = False

    def describe(t, end):
        return {
            "id": t.id,
            "title": t.title,
            "owner": t.owner,
            "due": t.due,
            "finish": end,
            "overdue": max((today - t.due).days, 0) if t.due else None,
            "blocked": t.status == "blocked",
            "reason": blockers.get(t.id),
            "requires": sorted(parents[t.id]),
            "buffer_days": (due - end).days
            if end and due and end <= due
            else 0
            if end and due
            else None,
        }

    while queue:
        k = queue.popleft()
        t = active[k]
        prior = [finish[p] for p in parents[k]]
        inherited = any(p in affected for p in parents[k])
        late = bool(t.due and t.due < today)
        blocked = t.status == "blocked"
        forecast = t.forecast_due
        expired = bool(forecast and forecast < today)
        explicit = forecast if forecast and not expired else None
        start = max([today, *filter(None, prior)])
        days = t.remaining_days
        # 未解除的阻礙需要明確的預計完成日。相依工作沒有工期時不能假設當天完成。
        end = None
        if None not in prior and (not blocked or explicit):
            if days is not None and days <= (date.max - start).days:
                end = max(explicit or date.min, start + timedelta(days=days))
            elif explicit and explicit >= start and not inherited:
                end = explicit
            elif not (inherited or late or expired or forecast) and t.due and t.due >= start:
                end = t.due
        finish[k] = end
        slipped = bool(t.due and end and end > t.due)
        beyond = bool(due and (end or explicit or t.due or date.min) > due)
        conflict = bool(t.due and start > t.due or explicit and start > explicit)
        if blocked or late or expired or inherited or slipped or beyond or conflict:
            affected[k] = describe(t, end)
            if not inherited or blocked or late or expired or (explicit and t.due and explicit > t.due):
                roots.append(k)
            parallel |= len(children[k]) > 1 or len(parents[k]) > 1
        for child in children[k]:
            pending[child] -= 1
            if not pending[child]:
                queue.append(child)

    unresolved = [k for k in active if k not in finish]
    for k in unresolved:
        affected[k] = describe(active[k], None)
    if not affected and not late_plan and not milestones:
        return None
    uncertain |= bool(unresolved or not due or not finish or None in finish.values())
    estimated = None if uncertain else max(due, *finish.values())
    delay = (estimated - due).days if estimated else None
    advice = []
    if unresolved:
        advice.append("cycle")
    if uncertain:
        advice.append("confirm")
    if any(x["blocked"] for x in affected.values()):
        advice.append("unblock")
    if delay:
        advice.append("notify")
    if parallel or len(affected) > len(roots):
        advice.append("parallel")
    if not delay and not uncertain:
        advice.append("buffer")
    return {
        "due": due,
        "estimated": estimated,
        "days": delay,
        "cycle": bool(unresolved),
        "late_plan": late_plan,
        "milestones": [x["title"] for x in milestones],
        "roots": roots,
        "tasks": list(affected.values()),
        "missing": [k for k in active if not finish.get(k)],
        "advice": advice[:3],
        "source": "rules",
        "actions": [ADVICE[k] for k in advice[:3]],
    }
