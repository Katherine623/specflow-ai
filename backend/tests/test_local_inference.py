import json

import httpx
import pytest

from app import ai, ollama


def test_ollama_explicit_opt_in(monkeypatch):
    monkeypatch.setenv("AI_MODE", "ollama")
    monkeypatch.setenv("APP_ENV", "production")
    assert not ollama.enabled()
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.setenv("SPECFLOW_LAMBDA", "1")
    assert not ollama.enabled()
    monkeypatch.delenv("SPECFLOW_LAMBDA")
    assert ollama.enabled()


@pytest.mark.parametrize("invalid", ["model", "empty", "truncated", "ok"])
def test_local_analysis_contract(monkeypatch, invalid):
    monkeypatch.setenv("AI_MODE", "ollama")
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.delenv("SPECFLOW_LAMBDA", raising=False)
    inputs = {"original": "只允許本人下載本部門的明細", "title": "部門報表", "customer": "excluded"}

    def handle(req):
        assert req.url.host == "127.0.0.1" and req.url.port == 11434
        if req.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": ollama.MODEL, "size": 100}]})
        payload = json.loads(req.content)
        assert "excluded" not in req.content.decode() and payload["stream"] is False
        item = {k: "驗證資料" for k in ollama.Draft.model_fields}
        for k in ollama.CATEGORIES:
            item[k] = {"given": "主管", "when": "下載", "then": "只回傳本部門資料"}
        item.update(
            questions=[], priority="Should Have", severity="High", level="High", probability="Low"
        )
        if invalid == "empty":
            item["issue_summary"] = ""
        return httpx.Response(
            200,
            json={
                "model": "wrong" if invalid == "model" else ollama.MODEL,
                "done": True,
                "done_reason": "length" if invalid == "truncated" else "stop",
                "message": {"content": json.dumps(item)},
                "eval_count": 24,
                "prompt_eval_count": 37,
            },
        )

    real = httpx.Client

    def local(**kwargs):
        assert not kwargs["trust_env"] and not kwargs["follow_redirects"]
        return real(**kwargs, transport=httpx.MockTransport(handle))

    monkeypatch.setattr(ollama.httpx, "Client", local)
    provider = ai.provider("Ollama")
    if invalid != "ok":
        with pytest.raises(ValueError):
            provider.generate(inputs)
        # 失敗時仍保留原始輸出與用量，供分析紀錄保存。
        assert provider.trace["output_tokens"] == 24 and provider.trace["raw"]
        return
    result, tin, tout = provider.generate(inputs)
    assert (tin, tout) == (37, 24)
    assert (
        provider.trace["raw"]["issue_summary"] == "驗證資料" and provider.trace["model"] == ollama.MODEL
    )
    assert result.summary.source_reference == inputs["original"]
    assert len(result.criteria) == 5 and result.risks[0].impact == "High"
    assert all(x.review_status == "pending" for _, x in ai.items(result))


def local_model(monkeypatch, prompt_tokens, calls=None):
    """以假的 Ollama 回應取代 HTTP；calls 記錄實際送出的請求路徑。"""
    monkeypatch.setenv("AI_MODE", "ollama")
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.delenv("SPECFLOW_LAMBDA", raising=False)
    draft = {k: "Managers download their own department report" for k in ollama.Draft.model_fields}
    for k in ollama.CATEGORIES:
        draft[k] = {"given": "a signed-in manager", "when": "downloads", "then": "gets own rows"}
    draft.update(questions=[], priority="Should Have", severity="High", level="High", probability="Low")

    def handle(req):
        if calls is not None:
            calls.append(req.url.path)
        if req.url.path == "/api/tags":
            model = {"name": ollama.MODEL, "size": 100, "digest": "sha256abcdef0123"}
            return httpx.Response(200, json={"models": [model]})
        reply = {"content": json.dumps(draft, ensure_ascii=False)}
        return httpx.Response(
            200,
            json={
                "model": ollama.MODEL,
                "done": True,
                "done_reason": "stop",
                "message": reply,
                "eval_count": 30,
                "prompt_eval_count": prompt_tokens,
            },
        )

    real = httpx.Client
    monkeypatch.setattr(
        ollama.httpx, "Client", lambda **kw: real(**kw, transport=httpx.MockTransport(handle))
    )


@pytest.mark.parametrize(
    ("prompt_tokens", "accepted"),
    [(ollama.PROMPT_BUDGET - 1, True), (ollama.PROMPT_BUDGET, False), (ollama.NUM_CTX, False)],
)
def test_prompt_that_fills_the_context_is_rejected(monkeypatch, prompt_tokens, accepted):
    local_model(monkeypatch, prompt_tokens)
    inputs = {"original": "Managers download their own department report.", "title": "Report"}
    provider = ai.provider("Ollama")
    if accepted:
        result, tokens, _ = provider.generate(inputs)
        assert tokens == prompt_tokens and result.functional
        return
    with pytest.raises(ai.AnalysisError) as error:
        provider.generate(inputs)
    assert error.value.code == "input_too_long"
    # 仍保留原始輸出與用量，供分析紀錄保存。
    assert provider.trace["input_tokens"] == prompt_tokens and provider.trace["raw"]


def test_request_too_long_for_context_is_rejected_before_inference(monkeypatch):
    calls = []
    local_model(monkeypatch, 100, calls)
    provider = ai.provider("Ollama")
    with pytest.raises(ai.AnalysisError) as error:
        provider.generate({"original": "主管下載本部門明細報表。" * 300, "title": "部門明細"})
    assert error.value.code == "input_too_long" and calls == []


def live(client, monkeypatch):
    from test_work import workspace

    from app import requests as requirement_api

    headers, _ = workspace(client)
    monkeypatch.setattr(requirement_api, "DEMO", False)
    monkeypatch.setenv("LIVE_ORG", client.get("/api/me", headers=headers).json()["slug"])
    return headers


def submit(client, headers, original):
    body = {
        "title": "Department report",
        "customer": "Internal",
        "project": "Reports",
        "original": original,
        "source": "Email",
    }
    doc = client.post("/api/requirements", headers=headers, json=body).json()
    path = "/api/requirements/" + doc["id"]
    return doc, client.post(path + "/analyze", headers=headers, json={"revision": doc["revision"]})


def test_truncated_local_prompt_keeps_original_and_records_code(client, monkeypatch):
    from sqlalchemy import select

    from app.db import Analysis, Session, Usage

    headers = live(client, monkeypatch)
    local_model(monkeypatch, ollama.NUM_CTX)
    original = "Managers download their own department report. " * 40
    doc, res = submit(client, headers, original)
    res = res.json()
    assert res["status"] == "Draft" and res["error"] == "Analysis failed. Original saved."
    assert res["input"]["original"] == original.strip() and res["result"] is None
    failed = next(e for e in res["events"] if e["action"] == "analysis-failed")
    assert failed["details"]["error"] == "input_too_long"
    with Session() as s:
        a = s.scalars(select(Analysis).where(Analysis.requirement_id == doc["id"])).one()
        usage = s.scalars(select(Usage).where(Usage.analysis_id == a.id)).one()
        assert a.error == "input_too_long" and a.raw["summary"]
        assert usage.input_tokens == ollama.NUM_CTX


def test_long_request_through_local_model_reaches_review(client, monkeypatch):
    headers = live(client, monkeypatch)
    local_model(monkeypatch, 1300)
    key = "Managers can only download the detail report of their own department."
    sentences = [f"Background note {i} describes an unrelated existing process." for i in range(80)]
    original = " ".join([*sentences[:40], key, *sentences[40:]])
    assert len(original) > 4500 and ollama.min_tokens(original) < ollama.PROMPT_BUDGET // 2
    _, res = submit(client, headers, original)
    res = res.json()
    assert res["status"] == "Pending Review" and res["error"] is None
    assert res["ai"]["provider"] == "Ollama" and res["ai"]["model"] == ollama.MODEL + "@sha256abcdef"
    # 引文改為原文中最相關的一句，仍為逐字片段且不超過上限。
    assert res["result"]["functional"][0]["source_reference"] == key
    assert all(len(x["source_reference"]) <= 4000 for x in res["result"]["criteria"])
