import json
from datetime import date, timedelta
from uuid import uuid4

import pytest
from test_owner_nova import owner
from test_requests import data

from app import aws_entry, nova, workflow
from app.db import Requirement, Session, now
from app.rc import advice
from app.rc.models import AdviceJob, ProjectPlan


def bridge(monkeypatch):
    monkeypatch.setenv("QUEUE_ARN", "queue")
    monkeypatch.setenv(
        "BEDROCK_BRIDGE_ARN",
        "arn:aws:lambda:ap-northeast-1:000000000000:function:specflow-showcase-bedrock-Model-private",
    )


def model(result):
    tool = {"name": "emit_project_advice", "input": result}
    return {
        "output": {"message": {"role": "assistant", "content": [{"toolUse": tool}]}},
        "stopReason": "tool_use",
        "usage": {"inputTokens": 21, "outputTokens": 32},
    }


def test_scope_consent_replay_and_failure(client, pm, access, monkeypatch):
    url = "/api/advice"
    admin, other, viewer = access("Admin"), access(org="b"), access("Viewer")
    queued, calls = [], []
    payload = {"kind": "assistant", "question": "ask user@example.org api_key=bad https://example.org"}

    def prepare(h, **extra):
        return client.post(url + "/preview", headers=h, json={**payload, **extra})

    assert prepare(pm).status_code == 403
    owner(monkeypatch)
    monkeypatch.setattr(workflow, "enqueue", lambda _, body: queued.append(body))
    assert prepare(other).status_code == prepare(viewer).status_code == 403
    assert prepare(pm, context={"malicious": "text"}).status_code == 422
    assert prepare(pm, kind="impact", rid=str(uuid4())).status_code == 404
    doc = prepare(pm).json()
    jid = doc["id"]
    path = url + "/" + jid
    assert client.get(path, headers=admin).status_code == 404
    assert client.get(path, headers=other).status_code == 403
    assert "example.org" not in str(doc) and "bad" not in str(doc)
    assert client.post(path + "/confirm", headers=pm, json={"confirm_bedrock": False}).status_code == 409
    assert not queued
    for _ in range(2):
        assert (
            client.post(path + "/confirm", headers=pm, json={"confirm_bedrock": True}).status_code == 202
        )
    assert queued == ["advice:" + jid]
    bridge(monkeypatch)
    monkeypatch.setattr(aws_entry, "configure", lambda: None)

    def invoke(raw):
        calls.append(json.loads(raw))
        return model({"text": "先確認交付日"})

    monkeypatch.setattr(nova, "call_bridge", invoke)
    event = {"Records": [{"eventSourceARN": "queue", "body": queued[0], "messageId": "x"}]}
    for _ in range(2):
        assert aws_entry.analyze_batch(event, None) == {"batchItemFailures": []}
    assert len(calls) == 1 and calls[0]["context"] == doc["context"]
    assert client.get(path, headers=pm).json() == {"state": "done", "result": {"text": "先確認交付日"}}
    with Session() as s:
        s.get(AdviceJob, jid).created_at = now() - timedelta(hours=1)
        s.commit()
    assert client.get(path, headers=pm).status_code == 404
    for failure in ["enqueue", "model", "disabled"]:
        job_id = prepare(pm).json()["id"]
        path = url + "/" + job_id

        def fail(*args):
            raise ValueError("sensitive")

        with monkeypatch.context() as patch:
            if failure == "enqueue":
                patch.setattr(workflow, "enqueue", fail)
            else:
                patch.setattr(nova, "call_bridge", fail)
            result = client.post(path + "/confirm", headers=pm, json={"confirm_bedrock": True})
            assert result.status_code == (503 if failure == "enqueue" else 202)
            if failure == "disabled":
                patch.delenv("OWNER_BEDROCK_ENABLED")
                patch.setattr(nova, "call_bridge", invoke)
            advice.process_advice(job_id)
        assert client.get(path, headers=pm).json() == {"state": "failed", "result": None}
    assert len(calls) == 1
    with Session() as s:
        assert s.get(AdviceJob, jid).data == {}


def test_scoped_snapshots_and_uncapped_calls(client, pm, monkeypatch):
    doc = client.post(
        "/api/requirements", headers=pm, json={**data, "project": "營運" + str(uuid4())}
    ).json()
    rid = doc["id"]
    assert (
        client.post(
            "/api/requirements/" + rid + "/analyze", headers=pm, json={"revision": doc["revision"]}
        ).status_code
        == 200
    )
    criterion = client.get("/api/quality/" + rid, headers=pm).json()["criteria"][0]["ac_id"]
    project = doc["input"]["project"]
    with Session() as s:
        r = s.get(Requirement, rid)
        s.add(
            ProjectPlan(
                organization_id=r.organization_id,
                project_id=r.project_id,
                due=date(2020, 1, 1),
                status="active",
            )
        )
        s.commit()
    owner(monkeypatch)
    bridge(monkeypatch)
    queued, calls = [], []
    monkeypatch.setattr(workflow, "enqueue", lambda _, msg: queued.append(msg))

    def invoke(raw):
        body = json.loads(raw)
        calls.append(body["kind"])
        if body["kind"] == "weekly":
            return model({"zh": "週報", "en": "Weekly report"})
        if body["kind"] == "tests":
            return model(dict.fromkeys(["title", "steps", "expected", "preconditions"], "測試"))
        return model({"text": "核對"})

    monkeypatch.setattr(nova, "call_bridge", invoke)
    for payload in [
        {"kind": "focus", "rid": rid},
        {"kind": "risk", "project": project},
        {"kind": "delay", "project": project},
        {"kind": "risk"},
        {"kind": "weekly", "project": project},
        {"kind": "impact", "rid": rid},
        {"kind": "impact", "rid": rid, "proposal": "調整權限"},
        {"kind": "tests", "rid": rid, "criteria": [criterion]},
        {"kind": "followup", "rid": rid},
        *[{"kind": "assistant", "question": "今天該先做什麼？", "rid": rid} for _ in range(4)],
    ]:
        preview = client.post("/api/advice/preview", headers=pm, json=payload)
        assert preview.status_code == 200, preview.text
        assert "customer" not in preview.json()["context"]
        path = "/api/advice/" + preview.json()["id"]
        assert (
            client.post(path + "/confirm", headers=pm, json={"confirm_bedrock": True}).status_code == 202
        )
        advice.process_advice(queued[-1].split(":")[1])
        assert client.get(path, headers=pm).json()["state"] == "done"
    assert len(calls) == 13


def test_invalid_advice_rejected():
    with pytest.raises(ValueError):
        advice.extract(model({"zh": "只有中文"}), "weekly")
    with pytest.raises(ValueError):
        advice.extract(model({"text": "", "url": "unsafe"}), "assistant")
