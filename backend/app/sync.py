"""工單讀取、快照套用及可恢復的排程。既有建單狀態由 jira.py 單獨管理。"""

import asyncio
import logging
import random
from contextlib import asynccontextmanager
from datetime import timedelta

from sqlalchemy import and_, func, or_, select, update

from .db import (
    DEMO,
    Delivery,
    Issue,
    Org,
    Session,
    StatusHistory,
    SyncRun,
    Version,
    WebhookReceipt,
    env,
    now,
    uuid,
)
from .jira_read import ReadFailure, read_live, read_mock, stage_for


def interval():
    return max(30, int(env("JIRA_SYNC_INTERVAL_SECONDS", "900")))


def cooldown(s, issue):
    if issue.mode != "Live":
        return None
    return s.scalar(
        select(func.max(Delivery.retry_after))
        .join(Issue)
        .where(
            Delivery.organization_id == issue.organization_id,
            Issue.organization_id == issue.organization_id,
            Issue.remote == issue.remote,
            Issue.mode == "Live",
            Delivery.error_code == "rate_limited",
            Delivery.retry_after > now(),
        )
    )


def unavailable(s, issue, d):
    return (d.retry_after if d and d.retry_after and d.retry_after > now() else None) or cooldown(
        s, issue
    )


def apply_read(s, org, i, v, d, trigger, actor=None, scenario=None, event_at=None):
    """呼叫者鎖定既有議題。狀態、紀錄及重試排程在同一交易提交。"""
    if d is None:
        d = Delivery(organization_id=org.id, issue_id=i.id, key=i.key, failures=0)
        s.add(d)
    d.run_number = (d.run_number or 0) + 1
    run = SyncRun(
        ordinal=d.run_number,
        id=uuid(),
        organization_id=org.id,
        issue_id=i.id,
        actor_id=actor,
        trigger=trigger,
        changes=[],
    )
    s.add(run)
    try:
        if i.mode == "Mock":
            data = read_mock(i, v, d, scenario)
            if event_at:
                data["remote_updated_at"] = event_at
        elif i.mode == "Live":
            data = read_live(org, i)
        else:
            raise ReadFailure("config_invalid")
    except Exception as exc:  # noqa: BLE001 - 未預期的讀取錯誤同樣記錄並退避，不在每輪重試
        e = exc if isinstance(exc, ReadFailure) else ReadFailure("unexpected", True)
        if e is not exc:
            logging.getLogger(__name__).warning("Jira read %s", type(exc).__name__)
        d.failures += 1
        d.error_code = run.code = e.code
        d.sync_state = run.outcome = "rate_limited" if e.code == "rate_limited" else "failed"
        retry = e.retry and d.failures <= 3
        wait = max(15 * 2 ** min(d.failures - 1, 3), e.delay) + random.randint(0, 5)
        scheduled_at = now()
        d.retry_after = scheduled_at + timedelta(seconds=wait) if e.delay else None
        d.next_sync_at = scheduled_at + timedelta(seconds=wait if retry else max(interval(), wait))
        if e.code == "rate_limited" and not e.delay:
            # 429 缺少 Retry-After 時暫停至下次定期讀取，不自行猜測短間隔。
            d.retry_after = d.next_sync_at
        if retry:
            run.retry_at = d.next_sync_at
        return d
    updated = data["remote_updated_at"]
    run.remote_updated_at = updated
    changed = [k for k, x in data.items() if getattr(d, k) != x]
    if d.remote_updated_at and (
        updated < d.remote_updated_at or (updated == d.remote_updated_at and changed)
    ):
        run.outcome = d.error_code = "stale"
        d.sync_state = "failed"
        d.next_sync_at = now() + timedelta(seconds=interval())
        return d
    run.outcome = "updated" if changed else "unchanged"
    run.changes = changed
    if d.status != data["status"] or d.category != data["category"]:
        s.flush()
        s.add(
            StatusHistory(
                organization_id=org.id,
                issue_id=i.id,
                run_id=run.id,
                previous=d.status,
                status=data["status"],
                category=data["category"],
                remote_updated_at=updated,
            )
        )
    for key, value in data.items():
        setattr(d, key, value)
    d.stage = stage_for(d.status, d.category_key)
    d.sync_state = "ok"
    d.failures = 0
    d.error_code = d.retry_after = None
    d.last_synced_at = now()
    d.next_sync_at = d.last_synced_at + timedelta(seconds=interval())
    s.execute(
        update(WebhookReceipt)
        .where(
            WebhookReceipt.organization_id == org.id,
            WebhookReceipt.issue_id == i.id,
            WebhookReceipt.state == "deferred",
        )
        .values(state="recovered")
    )
    return d


def initialize(s, i, v, org, seed=False):
    if i.mode == "Mock":
        apply_read(
            s, org, i, v, None, "seed" if seed else "created", scenario=None if seed else "normal"
        )
    else:
        s.add(
            Delivery(
                organization_id=i.organization_id,
                issue_id=i.id,
                key=i.key,
                url=i.url,
                next_sync_at=now(),
            )
        )


def linked():
    return (
        select(Issue, Version, Delivery)
        .join(
            Version,
            and_(Version.id == Issue.version_id, Version.organization_id == Issue.organization_id),
        )
        .outerjoin(
            Delivery,
            and_(Delivery.issue_id == Issue.id, Delivery.organization_id == Issue.organization_id),
        )
        .where(Issue.status == "Jira Created", Issue.key.is_not(None))
    )


def lock_linked(s, *conditions, skip_locked=False):
    # PostgreSQL 等待列鎖後要重新讀取快照，才能看到前一交易剛提交的同步序號。
    lock = select(Issue.id).where(*conditions).with_for_update(of=Issue, skip_locked=skip_locked)
    iid = s.scalar(lock)
    if not iid:
        return None
    return s.execute(linked().where(Issue.id == iid)).first()


def backfill(s):
    rows = s.execute(
        linked().add_columns(Org).join(Org, Org.id == Issue.organization_id).where(Delivery.id.is_(None))
    ).all()
    for i, v, _, org in rows:
        initialize(s, i, v, org, True)
    s.commit()


def pending(oid, issue_id):
    return and_(
        WebhookReceipt.organization_id == oid,
        WebhookReceipt.issue_id == issue_id,
        WebhookReceipt.state == "pending",
    )


def process_due(s, oid, iid):
    row = lock_linked(s, Issue.organization_id == oid, Issue.id == iid, skip_locked=True)
    if not row:
        return False
    i, v, d = row
    org = s.get(Org, oid)
    if not org.jira_enabled or unavailable(s, i, d):
        return False
    receipts = s.scalars(select(WebhookReceipt).where(pending(oid, iid))).all()
    if not receipts and d and d.next_sync_at and d.next_sync_at > now():
        return False
    trigger = "webhook" if receipts else "scheduled"
    if (
        not receipts
        and d
        and d.failures
        and s.scalar(
            select(SyncRun.retry_at).where(
                SyncRun.organization_id == oid, SyncRun.issue_id == iid, SyncRun.ordinal == d.run_number
            )
        )
    ):
        trigger = "retry"
    state = apply_read(s, org, i, v, d, trigger)
    for receipt in receipts:
        receipt.state = "processed" if state.sync_state == "ok" else "deferred"
    s.commit()
    return True


def run_due(limit=25):
    """只撈到期工作，單筆交易避免其他工單隨一筆失敗一起回滾。"""
    queued = select(WebhookReceipt.id).where(pending(Issue.organization_id, Issue.id)).exists()
    query = (
        select(Issue.organization_id, Issue.id)
        .join(Org, Org.id == Issue.organization_id)
        .outerjoin(
            Delivery,
            and_(Delivery.issue_id == Issue.id, Delivery.organization_id == Issue.organization_id),
        )
        .where(
            Org.jira_enabled.is_(True),
            Issue.status == "Jira Created",
            Issue.key.is_not(None),
            or_(Delivery.next_sync_at.is_(None), Delivery.next_sync_at <= now(), queued),
            or_(Delivery.retry_after.is_(None), Delivery.retry_after <= now()),
        )
        .order_by(queued.desc(), Delivery.next_sync_at.asc().nulls_first(), Issue.id)
        .limit(limit)
    )
    allowed = Issue.mode == "Mock"
    from . import delivery_bridge

    if (
        (not DEMO or delivery_bridge.enabled())
        and env("JIRA_READ_ENABLED", "false").lower() == "true"
        and env("JIRA_MODE") == "live"
    ):
        allowed = or_(allowed, and_(Issue.mode == "Live", Org.slug == env("LIVE_ORG", "primary")))
    query = query.where(allowed)
    with Session() as s:
        work = s.execute(query).all()
    completed = 0
    for oid, iid in work:
        try:
            with Session() as s:
                completed += int(process_due(s, oid, iid))
        except Exception as exc:  # noqa: BLE001 - 單筆失敗不可中斷其他工單與背景工作
            logging.getLogger(__name__).warning("Jira sync %s", type(exc).__name__)
    return completed


def refresh_oauth():
    from .jira_oauth import AuthProblem, token

    try:
        token()
    except AuthProblem:
        # 不記錄權杖或回應內容，讀取工單時由同步紀錄呈現失敗。
        return
    except Exception as exc:  # noqa: BLE001 - 換發失敗不可停止背景工作
        logging.getLogger(__name__).warning("Jira token refresh %s", type(exc).__name__)


def github_due():
    from .rc.connectors import due

    due()


async def worker(stop):
    from .jira_client import oauth_enabled

    next_refresh = 0.0
    while not stop.is_set():
        steps = []
        clock = asyncio.get_running_loop().time()
        if not DEMO and env("JIRA_MODE") == "live" and oauth_enabled() and clock >= next_refresh:
            next_refresh = clock + 30
            steps.append(("refresh", refresh_oauth))
        steps.append(("jira", run_due))
        if env("GITHUB_WORKER_ENABLED", "true").lower() == "true":
            steps.append(("github", github_due))
        # 每個步驟各自攔截例外：任一步驟失敗只記錄型別，迴圈與其他步驟持續執行。
        for name, step in steps:
            try:
                await asyncio.to_thread(step)
            except Exception as exc:  # noqa: BLE001 - 背景工作不可因單次例外停止
                logging.getLogger(__name__).warning("Background %s %s", name, type(exc).__name__)
        try:
            await asyncio.wait_for(stop.wait(), timeout=5)
        except TimeoutError:
            continue


@asynccontextmanager
async def lifespan(app):
    enabled = env("JIRA_WORKER_ENABLED", "true").lower() == "true"
    stop = asyncio.Event()
    task = asyncio.create_task(worker(stop)) if enabled else None
    try:
        yield
    finally:
        stop.set()
        if task:
            await task
