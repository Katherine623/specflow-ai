"""僅接收 Jira Cloud 管理員簽署的 issue_updated。Live 事件只觸發回讀。"""

import hashlib
import hmac
import json
import re
import secrets
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from starlette.concurrency import run_in_threadpool

from .auth import DB, check
from .db import DEMO, Issue, Org, WebhookReceipt, env, now
from .jira_client import target
from .jira_read import STATES, ReadFailure, live_settings
from .sync import apply_read, lock_linked, unavailable

router = APIRouter()
MAX_BODY = 1024 * 1024


def signature(secret, body):
    return "sha256=" + hmac.digest(secret.encode("utf-8"), body, "sha256").hex()


def parse(raw, secret, signed):
    check(
        secret
        and re.fullmatch(r"sha256=[a-f0-9]{64}", signed)
        and hmac.compare_digest(signature(secret, raw), signed),
        "Invalid signature",
        401,
    )
    try:
        payload = json.loads(raw)
        if payload["webhookEvent"] != "jira:issue_updated":
            return None
        issue = payload["issue"]
        key = issue["key"]
        stamp = payload["timestamp"]
        if not isinstance(key, str) or not isinstance(stamp, int) or stamp < 1:
            raise ValueError
        ts = datetime.fromtimestamp(stamp / 1000, UTC).replace(tzinfo=None)
        if ts > now() + timedelta(minutes=5):
            raise ValueError
        fields = issue.get("fields") or {}
        project = (fields.get("project") or {}).get("key")
        status = (fields.get("status") or {}).get("name")
        return key, ts, project, status
    except (
        ValueError,
        OverflowError,
        AttributeError,
        OSError,
        TypeError,
        KeyError,
        RecursionError,
    ) as e:
        raise HTTPException(400, "Malformed webhook") from e


def receive(s, org, mode, secret, raw, signed, event_id):
    parsed = parse(raw, secret, signed)
    if not parsed or not org or not org.jira_enabled:
        return "ignored"
    key, ts, project, status = parsed
    digest = hashlib.sha256(raw).hexdigest()
    event_id = event_id or digest
    check(len(event_id) <= 256, "Invalid identifier", 400)
    remote = "mock://local/DEMO"
    if mode == "Live":
        try:
            remote = target(live_settings(org))
        except ReadFailure as e:
            raise HTTPException(503, "Webhook unavailable") from e
    if project and project != remote.rsplit("/", 1)[1]:
        return "ignored"
    row = lock_linked(
        s, Issue.organization_id == org.id, Issue.mode == mode, Issue.remote == remote, Issue.key == key
    )
    if not row:
        return "ignored"
    i, v, d = row
    previous = s.scalar(
        select(WebhookReceipt).where(
            WebhookReceipt.organization_id == org.id,
            or_(WebhookReceipt.event_id == event_id, WebhookReceipt.body_digest == digest),
        )
    )
    if previous:
        if previous.issue_id == i.id:
            previous.duplicates += 1
        return "duplicate"
    latest = s.scalar(
        select(WebhookReceipt.event_at)
        .where(WebhookReceipt.organization_id == org.id, WebhookReceipt.issue_id == i.id)
        .order_by(WebhookReceipt.event_at.desc())
        .limit(1)
    )
    stale = (latest and ts < latest) or (d and d.remote_updated_at and ts < d.remote_updated_at)
    receipt = WebhookReceipt(
        organization_id=org.id,
        issue_id=i.id,
        event_id=event_id,
        body_digest=digest,
        event_at=ts,
        state="stale" if stale else "pending",
    )
    s.add(receipt)
    s.flush()
    if not stale and mode == "Mock" and not unavailable(s, i, d):
        choice = next((k for k, x in STATES.items() if x[0] == status), None)
        snapshot = apply_read(s, org, i, v, d, "webhook", scenario=choice, event_at=ts)
        receipt.state = "processed" if snapshot.sync_state == "ok" else "stale"
    return receipt.state


def ingest(s, body, signed, event_id):
    secret = env("JIRA_WEBHOOK_SECRET", "")
    check(secret, "Webhook disabled", 503)
    slug = env("JIRA_WEBHOOK_ORG", "a") if DEMO else env("LIVE_ORG", "primary")
    org = s.scalar(select(Org).where(Org.slug == slug))
    try:
        state = receive(s, org, "Mock" if DEMO else "Live", secret, body, signed, event_id)
        s.commit()
    except IntegrityError as e:
        s.rollback()
        if not s.scalar(
            select(WebhookReceipt.id).where(
                WebhookReceipt.organization_id == org.id,
                or_(
                    WebhookReceipt.event_id == event_id,
                    WebhookReceipt.body_digest == hashlib.sha256(body).hexdigest(),
                ),
            )
        ):
            raise HTTPException(503, "Webhook unavailable") from e
        state = "duplicate"
    return {"result": state}


@router.post("/jira/webhook", status_code=202)
async def webhook(request: Request, s: DB):
    data = bytearray()
    async for chunk in request.stream():
        check(len(data) + len(chunk) <= MAX_BODY, "Payload too large", 413)
        data.extend(chunk)
    return await run_in_threadpool(
        ingest,
        s,
        bytes(data),
        request.headers.get("X-Hub-Signature", ""),
        request.headers.get("X-Atlassian-Webhook-Identifier", ""),
    )


def simulate(s, org, i, d, scenario):
    """只在授權的 Mock 工單內，以一次性金鑰重現簽章、重送及亂序。"""
    secret = secrets.token_hex(32)
    timestamp = max(
        now(), (d.remote_updated_at if d and d.remote_updated_at else now()) + timedelta(milliseconds=2)
    )

    def packet(ts, status):
        raw = json.dumps(
            {
                "timestamp": int(ts.replace(tzinfo=UTC).timestamp() * 1000),
                "webhookEvent": "jira:issue_updated",
                "issue": {
                    "key": i.key,
                    "fields": {"project": {"key": "DEMO"}, "status": {"name": status}},
                },
            }
        ).encode()
        return raw, signature(secret, raw), str(uuid4())

    first = packet(timestamp, "Ready for QA")
    second = first if scenario == "duplicate" else packet(timestamp - timedelta(minutes=10), "Done")
    result = []
    for p in (first, second):
        result.append(receive(s, org, "Mock", secret, *p))
        s.flush()
    return result
