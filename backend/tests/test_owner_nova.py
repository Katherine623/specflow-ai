import json

import pytest

from app import ai, nova, workflow
from app.db import AnalysisJob, Session


def owner(monkeypatch):
    for key, value in {
        "AWS_REGION": "ap-northeast-1",
        "APP_ENV": "private_demo",
        "SPECFLOW_LAMBDA": "1",
        "OWNER_SECRET_ARN": "fixture",
        "SITE_ENABLED": "true",
        "ANALYSIS_QUEUE_URL": "fixture",
        "BEDROCK_MODEL_ID": nova.MODEL,
        "OWNER_BEDROCK_ENABLED": "true",
    }.items():
        monkeypatch.setenv(key, value)


def test_owner_scope_and_minimum_input(monkeypatch, client, access):
    h = access()
    other = access("PM", "b")
    view = access("Viewer")
    owner(monkeypatch)

    def me(token=h):
        return client.get("/api/me", headers=token).json()

    assert me()["owner_bedrock"] and me()["ai"] == "Bedrock" and me()["jira"] == "Mock"
    assert not me(other)["owner_bedrock"] and not me(view)["owner_bedrock"]
    msg = json.loads(
        nova.payload({"original": "原文", "customer": "不可分享", "answers": {"問題": "答覆"}})
    )
    assert msg == {"original": "原文", "answers": {"問題": "答覆"}}
    monkeypatch.delenv("OWNER_SECRET_ARN")
    assert me()["ai"] == "Mock"


def test_owner_explicit_consent_failure_and_replay(monkeypatch, client, pm):
    owner(monkeypatch)
    jobs = []
    monkeypatch.setattr(workflow, "enqueue", lambda _, jid: jobs.append(jid))
    doc = client.post(
        "/api/requirements",
        headers=pm,
        json={k: v for k, v in ai.examples()[0].items() if k != "sample"},
    ).json()
    url = "/api/requirements/" + doc["id"]

    def send(**extra):
        return client.post(url + "/analyze", headers=pm, json={"revision": doc["revision"], **extra})

    assert send().status_code == 409
    assert send(simulate_failure=True, confirm_bedrock=True).status_code == 409
    assert not jobs
    assert send(confirm_bedrock=True).status_code == 202
    assert len(jobs) == 1
    monkeypatch.delenv("OWNER_SECRET_ARN")
    monkeypatch.setenv("QUEUE_ARN", "fixture")
    monkeypatch.setenv(
        "BEDROCK_BRIDGE_ARN",
        "arn:aws:lambda:ap-northeast-1:000000000000:function:specflow-showcase-bedrock-Model-abc",
    )
    attempts = []

    def unavailable(inputs):
        attempts.append(1)
        raise ValueError("unavailable")

    monkeypatch.setattr(nova, "invoke", unavailable)
    for _ in range(2):
        workflow.process_job(jobs[0])
    with Session() as s:
        assert s.get(AnalysisJob, jobs[0]).state == "failed"
    data = client.get(url, headers=pm).json()
    assert (
        attempts == [1]
        and data["status"] == doc["status"]
        and data["error"] == "Analysis failed. Original saved."
    )
    assert data["input"] == doc["input"]


def test_nova_structured_validation():
    raw = {
        "summary": "部門月報",
        "objective": "限制資料外洩",
        "role": "主管",
        "goal": "匯出月報",
        "benefit": "完成報表",
        "priority_reason": "核心流程",
        "issue_summary": "報表匯出",
        "priority": "Must Have",
        "features": [
            {
                "requirement": "主管匯出月報",
                "evidence": "月報",
                **{k: "Given 主管 When 匯出 Then 提供月報" for k in nova.CATEGORIES},
            }
        ],
        "risks": [
            {
                "description": "跨部門",
                "mitigation": "驗證部門",
                "owner": "PM",
                "probability": "Low",
                "impact": "High",
                "level": "High",
            }
        ],
        "questions": ["格式為何？"],
        "impact": ["API"],
        "nonfunctional": ["隱私"],
    }
    inputs = {"original": "主管匯出月報"}
    result = nova.convert(raw, inputs)
    assert len(result.criteria) == 5 and result.functional[0].id == "FR-001"
    parts = {"given": "主管", "when": "匯出", "then": "提供月報"}
    raw["features"][0]["normal"] = parts
    assert nova.convert(raw, inputs).criteria[0].content == "Given 主管 When 匯出 Then 提供月報"
    assert raw["features"][0]["normal"] == parts
    parts["then"] = ""
    with pytest.raises(ValueError):
        nova.convert(raw, inputs)
    parts["then"] = "提供月報"
    raw["features"][0]["evidence"] = "非原文"
    with pytest.raises(ValueError, match="Untraceable"):
        nova.convert(raw, inputs)
