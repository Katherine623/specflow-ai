import asyncio
import hmac
import json
import secrets
import time
from datetime import timedelta
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import event, select
from test_requests import data

from app import jira_events, jira_read, sync
from app.db import Delivery, Issue, Session, SyncRun, engine, now
from app.main import app


@pytest.fixture
def linked_issue(client, pm):
    doc = client.post("/api/requirements", headers=pm, json=data).json()
    path = "/api/requirements/" + doc["id"]
    for endpoint in ["/analyze", "/analyze", "/decision?approve=true", "/jira"]:
        res = client.post(
            path + endpoint,
            headers=pm,
            json={"revision": doc["revision"], "answers": {"Q-1": "主管"}, "confirm": True},
        )
        assert res.status_code == 200, res.text
        doc = res.json()
    return path, doc


def sync_case(client, pm, linked_issue, case=None, expected=200):
    path, doc = linked_issue
    res = client.post(
        path + "/sync", headers=pm, json={"issue_id": doc["issue"]["id"], "scenario": case}
    )
    assert res.status_code == expected, res.text
    return res.json()


def test_report_distinguishes_unreliable_sync(client, pm, linked_issue):
    sync_case(client, pm, linked_issue, "failure")

    def checks():
        items = client.get("/api/briefing", headers=pm).json()["items"]
        return next(x["source_checks"] for x in items if x["id"] == linked_issue[1]["id"])

    assert "sync_error" in checks()
    report = client.get("/api/briefing/weekly", headers=pm).json()
    assert "Jira · 同步異常" in report["zh"] and "Jira · Sync failed" in report["en"]
    sync_case(client, pm, linked_issue, "testing")
    assert not checks()


def test_batch_counts_requests_once_without_dropping_acceptance_rows(client, pm, linked_issue):
    rid = linked_issue[1]["id"]
    project = client.get("/api/trace", headers=pm, params={"rid": rid}).json()["rows"]
    assert len(project) > 1
    pid = project[0]["project_id"]
    scope = client.get("/api/trace", headers=pm).json()["rows"]
    ids = {row["rid"] for row in scope if row["project_id"] == pid}
    result = client.post(
        "/api/briefing/release-preview", headers=pm, json={"project_id": pid, "requirements": [rid]}
    )
    assert result.status_code == 200
    assert result.json()["selected"] == 1 and result.json()["excluded"] == len(ids) - 1


def test_read_fields_rbac_and_tenant(client, pm, access, linked_issue):
    path, doc = linked_issue
    for role in ["Viewer", "Engineer"]:
        headers = access(role)
        res = client.get(path + "/delivery", headers=headers).json()
        current = res["current"]
        assert current["jira_key"] == doc["issue"]["key"]
        assert current["jira_url"].startswith("/requirements/")
        assert all(
            k in current
            for k in (
                "jira_summary",
                "jira_status",
                "jira_category",
                "assignee",
                "jira_priority",
                "due_date",
                "jira_updated_at",
                "resolution",
                "last_synced_at",
                "risk",
            )
        )
        sync_case(client, headers, linked_issue, "done", 403)
    sync_case(client, access("Admin"), linked_issue, "testing")
    other = access("PM", "b")
    assert client.get(path + "/delivery", headers=other).status_code == 404
    sync_case(client, other, linked_issue, "done", 404)
    assert client.post(path + "/sync", headers=pm, json={"issue_id": str(uuid4())}).status_code == 404
    assert client.get(path + "/delivery?issue_id=" + str(uuid4()), headers=pm).status_code == 404


def test_stages_and_versions(client, pm, linked_issue):
    path, doc = linked_issue
    for scenario, stage, quick in [
        ("normal", "progress", "progress"),
        ("delayed", "progress", "overdue"),
        ("blocked", "blocked", "progress"),
        ("testing", "testing", "testing"),
        ("done", "done", "done"),
        ("reopened", "todo", "all"),
    ]:
        x = sync_case(client, pm, linked_issue, scenario)
        assert x["current"]["stage"] == stage
        listing = client.get(
            "/api/requirements",
            params={"delivery": quick, "q": doc["issue"]["key"], "sort": "overdue_days"},
            headers=pm,
        ).json()
        row = listing["items"][0]
        assert row["id"] == doc["id"]
        if scenario == "delayed":
            assert row["overdue_days"] == 4 and row["risk"] == "High"
        if scenario == "done":
            assert row["overdue_days"] == 0 and row["resolution"] == "Done"
        if scenario == "reopened":
            assert row["resolution"] is None and x["history"][0]["previous"] == "Done"
    latest = client.get(path, headers=pm).json()
    assert latest["revision"] == doc["revision"] and latest["status"] == "Jira Created"
    assert latest["issue"]["attempts"] == 1 and latest["result"] == doc["result"]
    updated = client.put(path, headers=pm, json=dict(data, revision=doc["revision"])).json()
    assert updated["status"] == "Draft" and updated["issue"] is None
    view = client.get(path + "/delivery", headers=pm).json()
    assert view["current"]["jira_version"] < view["version"]


def test_failure_retry_rate_limit_and_scheduler(client, pm, linked_issue):
    path, doc = linked_issue
    d = sync_case(client, pm, linked_issue, "failure")
    assert d["current"]["sync_state"] == "failed" and d["runs"][0]["retry_at"]
    assert (
        client.get("/api/requirements?delivery=error&q=" + doc["issue"]["key"], headers=pm).json()[
            "total"
        ]
        == 1
    )
    d2 = sync_case(client, pm, linked_issue, "rate_limit")
    assert d2["current"]["last_synced_at"] == d["current"]["last_synced_at"]
    sync_case(client, pm, linked_issue, None, 429)
    for trigger in ["retry", "scheduled"]:
        with Session() as s:
            item = s.scalar(select(Delivery).where(Delivery.issue_id == doc["issue"]["id"]))
            item.retry_after = item.next_sync_at = now() - timedelta(days=1)
            s.commit()
        assert sync.run_due(1000) >= 1
        refreshed = client.get(path + "/delivery", headers=pm).json()
        assert refreshed["current"]["sync_state"] == "ok" and refreshed["runs"][0]["trigger"] == trigger
    check = client.post(
        path + "/sync", headers=pm, json={"issue_id": doc["issue"]["id"], "reconcile": True}
    ).json()
    assert check["runs"][0]["outcome"] == "unchanged" and check["runs"][0]["trigger"] == "reconcile"


def test_signed_events_and_replay(client, pm, linked_issue, monkeypatch):
    path, doc = linked_issue
    secret = secrets.token_hex(32)
    monkeypatch.setenv("JIRA_WEBHOOK_SECRET", secret)
    monkeypatch.setenv("JIRA_WEBHOOK_ORG", "a")
    stamp = int(time.time() * 1000) + 2000

    def send(ts, identifier, good=True):
        body = json.dumps(
            {
                "timestamp": ts,
                "webhookEvent": "jira:issue_updated",
                "issue": {"key": doc["issue"]["key"], "fields": {"status": {"name": "Done"}}},
            }
        ).encode()
        signed = "sha256=" + hmac.digest(secret.encode(), body, "sha256").hex()
        return client.post(
            "/api/jira/webhook",
            content=body if good else body + b" ",
            headers={"X-Hub-Signature": signed, "X-Atlassian-Webhook-Identifier": identifier},
        )

    eid = str(uuid4())
    assert send(stamp, eid, False).status_code == 401
    assert send(stamp + 3600000, eid).status_code == 400
    assert client.post("/api/jira/webhook", content=b"0" * (1024**2 + 1)).status_code == 413
    assert send(stamp, eid).json()["result"] == "processed"
    assert send(stamp, eid).json()["result"] == "duplicate"
    assert send(stamp, str(uuid4())).json()["result"] == "duplicate"
    assert send(stamp - 5000, str(uuid4())).json()["result"] == "stale"
    detail = client.get(path + "/delivery", headers=pm).json()
    assert detail["current"]["stage"] == "done" and len(detail["history"]) == 2
    assert sum(x["duplicates"] for x in detail["webhooks"]) == 2
    assert secret not in json.dumps(detail)
    monkeypatch.setenv("JIRA_WEBHOOK_ORG", "missing")
    assert send(stamp, eid).json()["result"] == "ignored"
    monkeypatch.delenv("JIRA_WEBHOOK_SECRET")
    assert send(stamp, eid).status_code == 503


def test_scenario_events(client, pm, linked_issue):
    d = sync_case(client, pm, linked_issue, "duplicate")
    assert d["webhooks"][0]["duplicates"] == 1
    d = sync_case(client, pm, linked_issue, "out_of_order")
    assert any(x["state"] == "stale" for x in d["webhooks"])
    assert d["current"]["stage"] == "testing"


def test_list_query_count(client, pm, linked_issue):
    counts = []
    for size in [1, 100]:
        statements = []

        def count(conn, cursor, statement, parameters, context, executemany, statements=statements):
            statements.append(statement)

        event.listen(engine, "before_cursor_execute", count)
        try:
            res = client.get("/api/requirements?size=" + str(size), headers=pm)
            assert res.status_code == 200
            counts.append(len(statements))
        finally:
            event.remove(engine, "before_cursor_execute", count)
    assert counts[0] == counts[1] <= 5


@pytest.fixture
def live_transport(monkeypatch):
    monkeypatch.setattr(jira_read, "DEMO", False)
    monkeypatch.setenv("JIRA_READ_ENABLED", "true")
    monkeypatch.setenv("LIVE_ORG", "a")
    monkeypatch.setenv("JIRA_MODE", "live")
    monkeypatch.setenv("JIRA_BASE_URL", "https://example.atlassian.net")
    monkeypatch.setenv("JIRA_EMAIL", "test@example.invalid")
    monkeypatch.setenv("JIRA_API_TOKEN", secrets.token_hex(16))
    monkeypatch.setenv("JIRA_PROJECT_KEY", "SF")
    responses = []

    def handle(req):
        assert req.method == "GET"
        if req.url.path.endswith("mypermissions"):
            return httpx.Response(
                200, json={"permissions": {"BROWSE_PROJECTS": {"havePermission": True}}}
            )
        if "/issue/" not in req.url.path:
            return httpx.Response(200, json={})
        assert req.url.params["fields"] == jira_read.FIELDS
        return responses.pop(0)

    monkeypatch.setattr(
        jira_read.jira,
        "client",
        lambda cfg: httpx.Client(
            base_url="https://example.invalid/rest/api/3/", transport=httpx.MockTransport(handle)
        ),
    )
    return responses


def sample(key="SF-7", updated="2026-01-01T08:00:00.000+0800"):
    return httpx.Response(
        200,
        json={
            "key": key,
            "fields": {
                "summary": "Status read",
                "project": {"key": "SF"},
                "status": {
                    "name": "Testing",
                    "statusCategory": {"key": "indeterminate", "name": "In Progress"},
                },
                "assignee": {"displayName": "Engineer", "emailAddress": "private@example.invalid"},
                "updated": updated,
                "priority": {"name": "Highest"},
                "duedate": "2026-12-01",
                "resolution": None,
            },
        },
    )


def test_live_contract_and_rate(live_transport):
    org = SimpleNamespace(slug="a")
    issue = SimpleNamespace(remote="https://example.atlassian.net/SF", key="SF-7")
    live_transport.extend(
        [
            sample(),
            sample("SF-99"),
            httpx.Response(429, headers={"Retry-After": "127"}),
            httpx.Response(403),
        ]
    )
    read = jira_read.read_live(org, issue, probe=True)
    assert read["url"].endswith("/browse/SF-7") and read["assignee"] == "Engineer"
    assert "private@" not in str(read) and read["remote_updated_at"].hour == 0
    with pytest.raises(jira_read.ReadFailure, match="project_mismatch"):
        jira_read.read_live(org, issue)
    with pytest.raises(jira_read.ReadFailure, match="rate_limited") as exc:
        jira_read.read_live(org, issue)
    assert exc.value.delay == 127 and exc.value.retry
    with pytest.raises(jira_read.ReadFailure, match="rate_limited") as unspecified:
        jira_read.check_response(httpx.Response(429))
    assert not unspecified.value.retry
    with pytest.raises(jira_read.ReadFailure, match="forbidden"):
        jira_read.read_live(org, issue)
    with pytest.raises(jira_read.ReadFailure, match="live_disabled"):
        jira_read.read_live(SimpleNamespace(slug="b"), issue)


def test_webhook_live_queues_then_reads(client, pm, linked_issue, live_transport, monkeypatch):
    path, doc = linked_issue
    monkeypatch.setattr(jira_events, "DEMO", False)
    secret = secrets.token_hex(32)
    monkeypatch.setenv("JIRA_WEBHOOK_SECRET", secret)
    number = doc["number"]
    with Session() as s:
        i = s.get(Issue, doc["issue"]["id"])
        i.remote = "https://example.atlassian.net/SF"
        i.mode = "Live"
        i.key = f"SF-{number}"
        d = s.scalar(select(Delivery).where(Delivery.issue_id == i.id))
        d.remote_updated_at = None
        s.commit()
    raw = json.dumps(
        {
            "webhookEvent": "jira:issue_updated",
            "timestamp": int(time.time() * 1000),
            "issue": {"key": i.key, "fields": {"status": {"name": "Done"}}},
        }
    ).encode()
    assert (
        client.post(
            "/api/jira/webhook",
            content=raw,
            headers={"X-Hub-Signature": jira_events.signature(secret, raw)},
        ).json()["result"]
        == "pending"
    )
    live_transport.append(sample(i.key))
    with Session() as s:
        assert sync.process_due(s, i.organization_id, i.id)
    d = client.get(path + "/delivery", headers=pm).json()
    assert d["current"]["jira_status"] == "Testing" and d["webhooks"][0]["state"] == "processed"
    assert d["runs"][0]["trigger"] == "webhook"
    live_transport.append(sample(i.key, "2025-01-01T01:00:00Z"))
    stale = sync_case(client, pm, linked_issue)
    assert stale["runs"][0]["outcome"] == "stale"
    assert stale["current"]["sync_error"] == "stale"
    assert stale["current"]["last_synced_at"] == d["current"]["last_synced_at"]
    live_transport.append(sample(i.key))
    assert sync_case(client, pm, linked_issue)["current"]["sync_state"] == "ok"

    # 另一筆已驗簽事件觸發讀取，若被限流必須留存未處理紀錄，並且不可提早重試。
    later = json.loads(raw)
    later["timestamp"] += 100
    raw = json.dumps(later).encode()
    response = client.post(
        "/api/jira/webhook", content=raw, headers={"X-Hub-Signature": jira_events.signature(secret, raw)}
    )
    assert response.json()["result"] == "pending"
    live_transport.append(httpx.Response(429, headers={"Retry-After": "120"}))
    with Session() as s:
        assert sync.process_due(s, i.organization_id, i.id)
        assert not sync.process_due(s, i.organization_id, i.id)
    blocked = client.get(path + "/delivery", headers=pm).json()
    assert "deferred" in {e["state"] for e in blocked["webhooks"]}
    assert blocked["current"]["jira_status"] == "Testing"
    sync_case(client, pm, linked_issue, None, 429)
    with Session() as s:
        snapshot = s.scalar(select(Delivery).where(Delivery.issue_id == i.id))
        assert snapshot.retry_after > now() + timedelta(seconds=100)
        snapshot.retry_after = snapshot.next_sync_at = now() - timedelta(days=1)
        s.commit()
    live_transport.append(sample(i.key))
    recovered = sync_case(client, pm, linked_issue)
    assert "recovered" in {e["state"] for e in recovered["webhooks"]}
    assert recovered["current"]["sync_state"] == "ok"
    live_transport.append(httpx.Response(429))
    paused = sync_case(client, pm, linked_issue)
    assert paused["runs"][0]["retry_at"] is None
    assert paused["current"]["retry_after"] == paused["current"]["next_sync_at"]
    sync_case(client, pm, linked_issue, None, 429)
    with Session() as s:
        snapshot = s.scalar(select(Delivery).where(Delivery.issue_id == i.id))
        snapshot.retry_after = snapshot.next_sync_at = now() - timedelta(days=1)
        s.commit()
        live_transport.append(sample(i.key))
        assert sync.process_due(s, i.organization_id, i.id)
    resumed = client.get(path + "/delivery", headers=pm).json()
    assert resumed["runs"][0]["trigger"] == "scheduled"
    monkeypatch.setenv("JIRA_READ_ENABLED", "false")
    sync_case(client, pm, linked_issue, None, 409)
    assert not client.get(path + "/delivery", headers=pm).json()["enabled"]


def test_worker_lifespan(pm, linked_issue, monkeypatch):
    path, doc = linked_issue
    with Session() as s:
        d = s.scalar(select(Delivery).where(Delivery.issue_id == doc["issue"]["id"]))
        d.next_sync_at = now() - timedelta(days=365)
        s.commit()
    monkeypatch.setenv("JIRA_WORKER_ENABLED", "true")
    with TestClient(app) as c:
        until = time.monotonic() + 9
        while True:
            result = c.get(path + "/delivery", headers=pm).json()
            assert result["scheduled"]
            if result["runs"][0]["trigger"] == "scheduled":
                break
            assert time.monotonic() < until, "背景工作未讀取到期工單"
            time.sleep(0.1)
        assert result["runs"][0]["outcome"] == "unchanged"


def test_delivery_versions_and_clock_rollback(client, pm, linked_issue):
    path, doc = linked_issue
    old_id = doc["issue"]["id"]
    with Session() as s:
        run = s.scalar(select(SyncRun).where(SyncRun.issue_id == old_id))
        run.created_at += timedelta(days=1)
        s.commit()
    old = sync_case(client, pm, linked_issue, "done")
    assert [x["ordinal"] for x in old["runs"]] == [2, 1]
    doc["result"]["summary"]["content"] = "新版本交付"
    edited = client.patch(path + "/review", headers=pm, json=doc).json()
    for action in ["/decision?approve=true", "/jira"]:
        response = client.post(
            path + action, headers=pm, json={"revision": edited["revision"], "confirm": True}
        )
        assert response.status_code == 200
        edited = response.json()
    new_id = edited["issue"]["id"]
    view = client.get(path + "/delivery", headers=pm).json()
    assert [x["issue_id"] for x in view["items"]] == [new_id, old_id]
    assert view["current"]["stage"] == "progress"
    assert len(view["history"]) == 3
    earlier = client.get(path + "/delivery?issue_id=" + old_id, headers=pm).json()
    assert earlier["current"]["stage"] == "done" and len(earlier["runs"]) == 2
    result = client.get("/api/requirements", headers=pm, params={"q": edited["issue"]["key"]}).json()
    assert result["items"][0]["issue_id"] == new_id


def test_disable_jira_preserves_history(client, linked_issue, pm, access):
    path, _ = linked_issue
    admin = access("Admin")
    name = client.get("/api/me", headers=admin).json()["org"]

    def enable(active):
        res = client.patch(
            "/api/organization", headers=admin, json={"name": name, "jira_enabled": active}
        )
        assert res.status_code == 200

    enable(False)
    try:
        sync_case(client, pm, linked_issue, "done", 403)
        view = client.get(path + "/delivery", headers=pm).json()
        assert not view["enabled"] and not view["scheduled"] and len(view["history"]) == 1
    finally:
        enable(True)
    assert sync_case(client, pm, linked_issue, "done")["current"]["stage"] == "done"


def test_unexpected_read_errors_are_recorded_and_isolated(client, pm, linked_issue, monkeypatch):
    path, doc = linked_issue

    def broken(*_args, **_kwargs):
        raise RuntimeError("parser bug")

    def due():
        with Session() as s:
            item = s.scalar(select(Delivery).where(Delivery.issue_id == doc["issue"]["id"]))
            item.next_sync_at = now() - timedelta(minutes=1)
            item.retry_after = None
            s.commit()

    monkeypatch.setattr(sync, "read_mock", broken)
    due()
    assert sync.run_due(1000) >= 1
    current = client.get(path + "/delivery", headers=pm).json()["current"]
    assert current["sync_state"] == "failed" and current["sync_error"] == "unexpected"
    seen = []
    monkeypatch.setattr(sync, "process_due", lambda *args: seen.append(args) or 1 / 0)
    due()
    assert sync.run_due(1000) == 0 and seen


def test_live_configuration_error_becomes_read_failure(live_transport, monkeypatch):
    def misconfigured(_settings):
        raise HTTPException(422, "Invalid Jira API origin")

    monkeypatch.setattr(jira_read.jira, "client", misconfigured)
    issue = SimpleNamespace(remote="https://example.atlassian.net/SF", key="SF-7")
    with pytest.raises(jira_read.ReadFailure, match="config_invalid"):
        jira_read.read_live(SimpleNamespace(slug="a"), issue)


def test_worker_survives_failing_steps(monkeypatch):
    calls = []

    def failing():
        calls.append("jira")
        raise HTTPException(422, "Invalid Jira API origin")

    monkeypatch.setattr(sync, "run_due", failing)
    monkeypatch.setattr(sync, "github_due", lambda: calls.append("github"))
    monkeypatch.setenv("GITHUB_WORKER_ENABLED", "true")

    async def scenario():
        stop = asyncio.Event()
        task = asyncio.create_task(sync.worker(stop))
        while len(calls) < 2:
            await asyncio.sleep(0.01)
        stop.set()
        await asyncio.wait_for(task, 10)

    asyncio.run(scenario())
    assert calls == ["jira", "github"]
