import json
import threading
import time
from datetime import timedelta

import httpx
import pytest
from sqlalchemy import select
from test_requests import data

from app import ai, workflow
from app.db import Analysis, AnalysisJob, Audit, Requirement, Session, Usage, Version, now


@pytest.mark.parametrize("sample", ai.examples())
def test_examples(sample):
    result, *_ = ai.MockProvider().generate(sample)
    ai.validate(result, sample)
    assert result.questions[0].priority == "Blocking"
    answered = {**sample, "answers": {result.questions[0].content: sample["sample"]}}
    clarified, *_ = ai.MockProvider().generate(answered)
    ai.validate(clarified, answered)
    assert clarified.criteria[-1].source_reference == sample["sample"]
    assert not any(q.priority == "Blocking" for q in clarified.questions)
    result.functional[0].source_reference = "fake quote"
    with pytest.raises(ValueError):
        ai.validate(result, sample)


def test_flow(client, pm):
    doc = client.post("/api/requirements", headers=pm, json=data).json()
    url = "/api/requirements/" + doc["id"]

    def call(action, **args):
        nonlocal doc
        res = client.post(url + action, headers=pm, json=dict(args, revision=doc["revision"]))
        assert res.status_code == 200, res.text
        doc = res.json()

    call("/analyze", simulate_failure=True)
    assert doc["error"] and doc["input"]["original"] == data["original"]
    call("/analyze")
    assert client.post(url + "/decision?approve=true", headers=pm, json=doc).status_code == 409
    call("/analyze", answers={"Q-1": "主管僅能下載本部門 CSV"})
    assert doc["status"] == "Pending Review"
    call("/decision?approve=true")
    assert doc["status"] == "Approved"
    orig = doc["ai"]["raw"]["summary"]["content"]
    doc["result"]["summary"]["content"] = "人工修正"
    saved = client.patch(url + "/review", headers=pm, json=doc).json()
    assert saved["status"] == "Pending Review"
    assert saved["ai"]["raw"]["summary"]["content"] == orig
    assert saved["result"]["summary"]["review_status"] == "edited"
    assert (
        client.get(url + "/versions/2", headers=pm).json()["result"]["questions"][0]["priority"]
        == "Blocking"
    )
    with Session() as s:
        assert len(s.scalars(select(Analysis).where(Analysis.requirement_id == doc["id"])).all()) == 3


class Recorder:
    """可控的分析供應商：保存原始輸出與用量，可修改輸出或在呼叫期間改動需求。"""

    model = "provider-x"

    def __init__(self, mutate=None, error=None, during=None):
        self.mutate, self.error, self.during, self.trace = mutate, error, during, {}

    def generate(self, inputs):
        if self.during:
            self.during()
        if self.error:
            raise self.error
        result, *_ = ai.MockProvider().generate(inputs)
        payload = result.model_dump()
        if self.mutate:
            self.mutate(payload)
        self.trace = {
            "raw": payload,
            "input_tokens": 11,
            "output_tokens": 22,
            "model": "provider-x-2026",
        }
        return ai.Result.model_validate(payload), 11, 22


def created(client, pm):
    doc = client.post("/api/requirements", headers=pm, json=data).json()
    return "/api/requirements/" + doc["id"], doc


def latest(rid):
    with Session() as s:
        a = s.scalars(
            select(Analysis).where(Analysis.requirement_id == rid).order_by(Analysis.created_at.desc())
        ).first()
        return a, s.scalars(select(Usage).where(Usage.analysis_id == a.id)).one()


def test_validation_runs_in_linear_time():
    sample = ai.examples()[0]
    result, *_ = ai.MockProvider().generate(sample)
    started = time.perf_counter()
    for field, value in [("criteria", "Given" + " " * 20000), ("story", "As a" + " I want to" * 20000)]:
        payload = result.model_dump()
        if field == "criteria":
            payload["criteria"][0]["content"] = value
        else:
            payload["story"]["content"] = value
        stored = ai.Result.model_validate(payload, context={"stored": True})
        with pytest.raises(ai.AnalysisError):
            ai.validate(stored, sample)
    assert time.perf_counter() - started < 0.5
    payload = result.model_dump()
    payload["summary"]["content"] = "x" * 4001
    with pytest.raises(ValueError, match="at most 4000"):
        ai.Result.model_validate(payload)
    payload["summary"]["content"] = "ok"
    payload["criteria"] = payload["criteria"] * 100
    with pytest.raises(ValueError, match="at most 300"):
        ai.Result.model_validate(payload)


def test_review_rejects_pathological_text_quickly(client, pm, monkeypatch):
    path, doc = created(client, pm)
    doc = client.post(path + "/analyze", headers=pm, json={"revision": doc["revision"]}).json()
    locks = []
    find = workflow.find
    monkeypatch.setattr(workflow, "find", lambda *args: locks.append(args[3:]) or find(*args))
    timings = []

    def patch(content):
        body = json.loads(json.dumps(doc["result"]))
        body["criteria"][0]["content"] = content
        started = time.perf_counter()
        res = client.patch(
            path + "/review", headers=pm, json={"revision": doc["revision"], "result": body}
        )
        timings.append(time.perf_counter() - started)
        return res

    over = patch("Given" + " " * 20000)
    assert over.status_code == 422 and "at most 4000" in over.json()["detail"]
    worker = threading.Thread(target=lambda: patch("Given" + " " * 3990))
    worker.start()
    started = time.perf_counter()
    assert client.get("/api/health").status_code == 200
    assert time.perf_counter() - started < 0.5
    worker.join(5)
    assert not worker.is_alive() and max(timings) < 0.5
    # 驗證失敗時不鎖定需求；通過驗證後才以版本號鎖定。
    assert all(args == () for args in locks)
    saved = patch("Given 主管登入 When 選擇本部門 Then 下載本部門報表")
    assert saved.status_code == 200 and locks[-1] == (doc["revision"],)


def test_failed_analysis_keeps_raw_output_usage_and_code(client, pm, monkeypatch):
    path, doc = created(client, pm)

    def broken(payload):
        payload["criteria"][0]["content"] = "No scenario keywords"

    monkeypatch.setattr(ai, "provider", lambda mode: Recorder(mutate=broken))
    res = client.post(path + "/analyze", headers=pm, json={"revision": doc["revision"]}).json()
    assert res["error"] == "Analysis failed. Original saved." and res["status"] == "Draft"
    a, usage = latest(doc["id"])
    assert a.error == "criteria_format" and a.raw["criteria"][0]["content"] == "No scenario keywords"
    assert a.model == "provider-x-2026" and (usage.input_tokens, usage.output_tokens) == (11, 22)
    monkeypatch.setattr(ai, "provider", lambda mode: Recorder(error=httpx.ReadTimeout("slow")))
    client.post(path + "/analyze", headers=pm, json={"revision": res["revision"]})
    a, usage = latest(doc["id"])
    assert a.error == "provider_timeout" and a.raw is None and usage.input_tokens is None


def test_reserved_labels_are_removed_from_model_output(client, pm, monkeypatch):
    path, doc = created(client, pm)

    def tagged(payload):
        payload["jira"]["labels"] = ["specflow", "sf-" + "0" * 36, "SF-legacy"]

    monkeypatch.setattr(ai, "provider", lambda mode: Recorder(mutate=tagged))
    res = client.post(path + "/analyze", headers=pm, json={"revision": doc["revision"]}).json()
    assert res["result"]["jira"]["labels"] == ["specflow"]
    assert res["ai"]["raw"]["jira"]["labels"][1].startswith("sf-") and not res["ai"].get("error")


def test_late_result_is_kept_but_not_applied(client, pm, monkeypatch):
    sent = []
    monkeypatch.setenv("ANALYSIS_QUEUE_URL", "test-only")
    monkeypatch.setattr(workflow, "enqueue", lambda url, job: sent.append(job))
    path, doc = created(client, pm)
    assert (
        client.post(path + "/analyze", headers=pm, json={"revision": doc["revision"]}).status_code == 202
    )

    def reset_meanwhile():
        with Session() as s:
            s.get(Requirement, doc["id"]).status = "Draft"
            s.commit()

    monkeypatch.setattr(ai, "provider", lambda mode: Recorder(during=reset_meanwhile))
    workflow.process_job(sent[0])
    a, usage = latest(doc["id"])
    with Session() as s:
        assert s.get(AnalysisJob, sent[0]).state == "obsolete"
    assert a.error == "superseded" and a.raw["summary"] and usage.output_tokens == 22
    current = client.get(path, headers=pm).json()
    assert current["status"] == "Draft" and current["version"] == 1 and current["result"] is None
    monkeypatch.delenv("ANALYSIS_QUEUE_URL")
    late = client.post(path + "/analyze", headers=pm, json={"revision": current["revision"]})
    assert late.status_code == 409
    a, usage = latest(doc["id"])
    assert a.error == "superseded" and a.raw and usage.input_tokens == 11


def test_recover_restores_previous_status_and_withdraws_job(client, pm, monkeypatch):
    path, doc = created(client, pm)
    doc = client.post(path + "/analyze", headers=pm, json={"revision": doc["revision"]}).json()
    assert doc["status"] == "Pending Clarification"
    sent = []
    monkeypatch.setenv("ANALYSIS_QUEUE_URL", "test-only")
    monkeypatch.setattr(workflow, "enqueue", lambda url, job: sent.append(job))
    assert (
        client.post(path + "/analyze", headers=pm, json={"revision": doc["revision"]}).status_code == 202
    )

    def stale():
        with Session() as s:
            r = s.get(Requirement, doc["id"])
            r.updated_at = now() - timedelta(minutes=6)
            s.commit()
            return r.revision

    restored = client.post(path + "/recover", headers=pm, json={"revision": stale()}).json()
    assert restored["status"] == "Pending Clarification" and restored["result"] == doc["result"]
    monkeypatch.setattr(ai, "provider", lambda mode: pytest.fail("withdrawn job must not run"))
    workflow.process_job(sent[0])
    with Session() as s:
        job = s.get(AnalysisJob, sent[0])
        assert job.state == "obsolete" and s.get(Analysis, job.analysis_id).error == "cancelled"
    # 沒有背景工作時，依開始分析時記錄的狀態恢復。
    monkeypatch.undo()
    path, doc = created(client, pm)
    client.post(path + "/analyze", headers=pm, json={"revision": doc["revision"]})
    with Session() as s:
        r = s.get(Requirement, doc["id"])
        r.status = "Analyzing"
        s.add(
            Audit(
                organization_id=r.organization_id,
                user_id=r.owner_id,
                requirement_id=r.id,
                action="analyzing",
                details={"mode": "Mock", "previous": "Pending Review"},
            )
        )
        s.commit()
    assert client.post(path + "/recover", headers=pm, json={"revision": stale()}).json()["status"] == (
        "Pending Review"
    )


def test_review_keeps_long_stored_fields_but_caps_new_edits(client, pm):
    original = "主管需要下載本部門報表" + "，並保留完整的稽核說明" * 420
    doc = client.post("/api/requirements", headers=pm, json=dict(data, original=original)).json()
    path = "/api/requirements/" + doc["id"]
    doc = client.post(path + "/analyze", headers=pm, json={"revision": doc["revision"]}).json()
    with Session() as s:
        version = s.scalars(
            select(Version).where(Version.requirement_id == doc["id"], Version.number == doc["version"])
        ).one()
        first = {**version.result["functional"][0], "source_reference": original}
        version.result = {**version.result, "functional": [first, *version.result["functional"][1:]]}
        s.commit()
    stored = client.get(path, headers=pm).json()
    body = json.loads(json.dumps(stored["result"]))
    body["summary"]["content"] = "主管下載本部門報表"
    saved = client.patch(
        path + "/review", headers=pm, json={"revision": stored["revision"], "result": body}
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["result"]["functional"][0]["source_reference"] == original
    body = json.loads(json.dumps(saved.json()["result"]))
    body["criteria"][0]["content"] = "Given " + "長" * 5000 + " When 下載 Then 拒絕"
    edited = client.patch(
        path + "/review", headers=pm, json={"revision": saved.json()["revision"], "result": body}
    )
    assert edited.status_code == 422
    assert edited.json()["detail"] == "criteria.0.content at most 4000 characters"
