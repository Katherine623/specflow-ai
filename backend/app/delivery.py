from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from .auth import DB, Actor, Editor, check
from .db import Issue, Org, StatusHistory, SyncRun, User, Version, WebhookReceipt, env
from .delivery_query import projection, serialize
from .jira_events import simulate
from .jira_read import ReadFailure, Scenario, live_settings
from .requests import find
from .sync import apply_read, interval, lock_linked, unavailable

router = APIRouter()


def details(s, m, r, iid=None):
    oid = m.organization_id
    proj = projection(oid, r.id)
    items = [serialize(x) for x in s.execute(select(proj).order_by(proj.c.jira_version.desc()))]
    selected = next((x for x in items if not iid or x["issue_id"] == str(iid)), None)
    check(not iid or selected, "Not found", 404)
    runs = []
    receipts = []
    history = []
    org = s.get(Org, oid)
    enabled = org.jira_enabled
    if selected:
        if selected["jira_mode"] == "Live":
            try:
                live_settings(org)
            except ReadFailure:
                enabled = False
        issue_id = selected["issue_id"]
        logs = (
            select(
                SyncRun.ordinal,
                SyncRun.trigger,
                SyncRun.outcome,
                SyncRun.code,
                SyncRun.changes,
                SyncRun.created_at,
                SyncRun.retry_at,
                SyncRun.remote_updated_at,
                User.name,
            )
            .outerjoin(User, User.id == SyncRun.actor_id)
            .where(SyncRun.organization_id == oid, SyncRun.issue_id == issue_id)
            .order_by(SyncRun.ordinal.desc())
            .limit(50)
        )
        runs = [dict(x._mapping) for x in s.execute(logs)]
        events = (
            select(
                WebhookReceipt.event_at,
                WebhookReceipt.state,
                WebhookReceipt.created_at,
                WebhookReceipt.duplicates,
            )
            .where(WebhookReceipt.organization_id == oid, WebhookReceipt.issue_id == issue_id)
            .order_by(WebhookReceipt.created_at.desc())
            .limit(50)
        )
        receipts = [dict(x._mapping) for x in s.execute(events)]
        changes = (
            select(
                StatusHistory.previous,
                StatusHistory.status,
                StatusHistory.remote_updated_at,
                StatusHistory.created_at,
                StatusHistory.category,
                Issue.key,
                Version.number,
                SyncRun.ordinal,
                SyncRun.trigger,
                User.name,
            )
            .select_from(StatusHistory)
            .join(Issue, Issue.id == StatusHistory.issue_id)
            .join(Version, Version.id == Issue.version_id)
            .join(SyncRun, SyncRun.id == StatusHistory.run_id)
            .outerjoin(User, User.id == SyncRun.actor_id)
            .where(
                Version.requirement_id == r.id,
                Version.organization_id == oid,
                Issue.organization_id == oid,
                StatusHistory.organization_id == oid,
                SyncRun.organization_id == oid,
            )
            .order_by(StatusHistory.remote_updated_at.desc(), SyncRun.ordinal.desc())
        )
        history = [dict(x._mapping) for x in s.execute(changes)]
    return {
        "items": items,
        "current": selected,
        "runs": runs,
        "webhooks": receipts,
        "history": history,
        "enabled": enabled,
        "scheduled": enabled
        and (env("JIRA_WORKER_ENABLED", "true").lower() == "true" or env("SYNC_SCHEDULED") == "true"),
        "interval": interval(),
        "version": r.version,
    }


@router.get("/requirements/{rid}/delivery")
def delivery(rid: UUID, s: DB, m: Actor, issue_id: UUID | None = None):
    return details(s, m, find(s, m, rid), issue_id)


class SyncInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    issue_id: UUID
    scenario: Scenario | None = None
    reconcile: bool = False


@router.post("/requirements/{rid}/sync")
def manual_sync(rid: UUID, body: SyncInput, s: DB, m: Editor):
    r = find(s, m, rid)
    org = s.get(Org, m.organization_id)
    check(org.jira_enabled, "Jira disabled")
    row = lock_linked(
        s,
        Issue.organization_id == org.id,
        Issue.id == str(body.issue_id),
        Issue.version_id.in_(
            select(Version.id).where(Version.requirement_id == r.id, Version.organization_id == org.id)
        ),
    )
    check(row, "Not found", 404)
    i, v, d = row
    check(i.mode == "Mock" or not body.scenario, "Sync scenarios apply to built-in issues only", 422)
    if i.mode == "Live":
        try:
            live_settings(org)
        except ReadFailure as exc:
            raise HTTPException(409, "Live reads disabled or unconfigured") from exc
    if unavailable(s, i, d):
        raise HTTPException(429, "Wait for Jira retry window")
    if body.scenario in ("duplicate", "out_of_order"):
        simulate(s, org, i, d, body.scenario)
    else:
        apply_read(
            s, org, i, v, d, "reconcile" if body.reconcile else "manual", m.user_id, body.scenario
        )
    s.commit()
    return details(s, m, r, body.issue_id)
