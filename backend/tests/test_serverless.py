import json
from datetime import timedelta
from uuid import UUID

import pytest
from sqlalchemy import select
from sqlalchemy.pool import NullPool
from test_requests import data

from app import aws_entry, workflow
from app.db import AnalysisJob, Member, Requirement, Session, Usage, create_db_engine, now


def new(client, pm):
    doc = client.post("/api/requirements", headers=pm, json=data).json()
    return "/api/requirements/" + doc["id"], doc["revision"]


def submit(client, pm, monkeypatch):
    sent = []
    monkeypatch.setenv("ANALYSIS_QUEUE_URL", "test-only")
    monkeypatch.setattr(workflow, "enqueue", lambda url, job: sent.append(job))
    path, revision = new(client, pm)
    result = client.post(path + "/analyze", headers=pm, json={"revision": revision})
    assert result.status_code == 202 and result.json()["status"] == "Analyzing"
    assert len(sent) == 1 and str(UUID(sent[0])) == sent[0]
    return path, sent[0]


def test_sqs_redelivery_and_scope(client, pm, access, monkeypatch):
    path, job = submit(client, pm, monkeypatch)
    assert client.get(path, headers=access(org="b")).status_code == 404
    assert (
        client.post(
            path + "/analyze",
            headers=pm,
            json={"revision": client.get(path, headers=pm).json()["revision"]},
        ).status_code
        == 409
    )
    monkeypatch.setattr(aws_entry, "configure", lambda: None)
    monkeypatch.setenv("QUEUE_ARN", "expected")
    record = {"eventSourceARN": "expected", "messageId": "ok", "body": job}
    bad = {**record, "messageId": "bad", "body": "broken"}
    wrong = {**record, "messageId": "wrong", "eventSourceARN": "other"}
    result = aws_entry.analyze_batch({"Records": [wrong, record, bad, record]}, None)
    assert result["batchItemFailures"] == [{"itemIdentifier": "wrong"}, {"itemIdentifier": "bad"}]
    doc = client.get(path, headers=pm).json()
    assert doc["version"] == 2 and doc["result"]["criteria"]
    with Session() as s:
        j = s.get(AnalysisJob, job)
        assert j.state == "done"
        assert len(s.scalars(select(Usage).where(Usage.analysis_id == j.analysis_id)).all()) == 1


def test_queue_unavailable(client, pm, monkeypatch):
    def fail(url, job):
        raise TimeoutError("never expose this")

    monkeypatch.setenv("ANALYSIS_QUEUE_URL", "test-only")
    monkeypatch.setattr(workflow, "enqueue", fail)
    path, revision = new(client, pm)
    res = client.post(path + "/analyze", headers=pm, json={"revision": revision})
    assert res.status_code == 503 and "never expose" not in res.text
    doc = client.get(path, headers=pm).json()
    assert doc["status"] == "Draft" and doc["input"]["original"] == data["original"]


def test_revoked_editor(client, pm, monkeypatch):
    from test_work import workspace

    editor, _ = workspace(client)
    path, job = submit(client, editor, monkeypatch)
    with Session() as s:
        s.get(Member, s.get(AnalysisJob, job).member_id).role = "Viewer"
        s.commit()
    workflow.process_job(job)
    doc = client.get(path, headers=editor).json()
    assert doc["status"] == "Draft" and not doc["result"]


def test_late_delivery_after_recover(client, pm, monkeypatch):
    path, job = submit(client, pm, monkeypatch)
    with Session() as s:
        r = s.get(Requirement, path.split("/")[-1])
        r.updated_at = now() - timedelta(minutes=6)
        s.commit()
        rev = r.revision
    assert client.post(path + "/recover", headers=pm, json={"revision": rev}).status_code == 200
    workflow.process_job(job)
    with Session() as s:
        assert s.get(AnalysisJob, job).state == "obsolete"
    assert client.get(path, headers=pm).json()["status"] == "Draft"


def test_local_queue_failure(client, pm, monkeypatch):
    monkeypatch.setenv("LOCAL_ASYNC_ANALYSIS", "true")
    path, revision = new(client, pm)
    result = client.post(
        path + "/analyze", headers=pm, json={"revision": revision, "simulate_failure": True}
    )
    assert result.status_code == 202
    doc = client.get(path, headers=pm).json()
    assert doc["error"] and doc["status"] == "Draft"


def test_http_and_schedule(monkeypatch, pm):
    from app import sync
    from app.rc import connectors

    calls = []
    monkeypatch.setattr(aws_entry, "configure", lambda: None)
    monkeypatch.setattr(aws_entry, "origin_key", lambda: "T" * 48)
    event = {
        "version": "2.0",
        "requestContext": {"http": {"method": "GET", "path": "/api/me", "sourceIp": "127.0.0.1"}},
        "headers": pm.copy(),
        "rawQueryString": "",
    }
    monkeypatch.setenv("SITE_ENABLED", "false")
    assert aws_entry.http(event, None)["statusCode"] == 403
    monkeypatch.setenv("SITE_ENABLED", "true")
    assert aws_entry.http(event, None)["statusCode"] == 403
    event["headers"]["x-specflow-origin"] = "T" * 48
    response = aws_entry.http(event, None)
    assert response["statusCode"] == 200 and json.loads(response["body"])["role"] == "PM"
    assert "x-specflow-origin" not in event["headers"]
    monkeypatch.setattr(sync, "run_due", lambda limit: calls.append(limit) or 3)
    monkeypatch.setattr(connectors, "due", lambda: calls.append("github"))
    assert aws_entry.synchronize({"action": "sync"}, None) == {"jira": 3}
    assert calls == [10, "github"]
    with pytest.raises(ValueError):
        aws_entry.synchronize({"action": "migrate"}, None)
    with pytest.raises(ValueError):
        aws_entry.migrate({"action": "sync"}, None)


def test_lambda_connection(monkeypatch):
    monkeypatch.setenv("SPECFLOW_LAMBDA", "1")
    engine = create_db_engine("sqlite://")
    assert isinstance(engine.pool, NullPool)
    engine.dispose()


def test_full_migration_only_initializes_empty_database(client, monkeypatch, tmp_path):
    from alembic import command

    from app import auth, db, sync

    steps = []
    monkeypatch.setattr(aws_entry, "configure", lambda: None)
    monkeypatch.setattr(aws_entry, "secret", lambda key, **kw: json.dumps({"password": "x"}))
    monkeypatch.setattr(command, "upgrade", lambda config, rev: steps.append("upgrade " + rev))
    monkeypatch.setattr(command, "check", lambda config: steps.append("check"))
    monkeypatch.setattr(aws_entry, "grant_runtime", lambda engine, password: steps.append("grant"))
    monkeypatch.setattr(auth, "bootstrap", lambda s: steps.append("bootstrap"))
    monkeypatch.setattr(sync, "backfill", lambda s: steps.append("backfill"))
    # 既有資料庫（已有資料表）必須走審核過的升級流程，不得重跑完整遷移與初始化。
    with pytest.raises(RuntimeError, match="reviewed upgrade"):
        aws_entry.migrate({"action": "migrate"}, None)
    assert steps == []
    empty = create_db_engine("sqlite:///" + str(tmp_path / "empty.db"))
    monkeypatch.setattr(db, "engine", empty)
    assert aws_entry.migrate({"action": "migrate"}, None) == {"migrated": True}
    assert steps == ["upgrade head", "check", "grant", "bootstrap", "backfill"]
    empty.dispose()
