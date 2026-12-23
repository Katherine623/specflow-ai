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


def test_long_request_through_local_model_reaches_review(client, monkeypatch):
    from test_work import workspace

    from app import requests as requirement_api

    headers, _ = workspace(client)
    monkeypatch.setattr(requirement_api, "DEMO", False)
    monkeypatch.setenv("LIVE_ORG", client.get("/api/me", headers=headers).json()["slug"])
    monkeypatch.setenv("AI_MODE", "ollama")
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.delenv("SPECFLOW_LAMBDA", raising=False)
    key = "主管只能下載本部門的明細報表。"
    sentences = [f"背景說明第{i}段，與這次變更無關的既有流程。" for i in range(220)]
    original = "".join([*sentences[:100], key, *sentences[100:]])
    assert len(original) > 4500
    draft = {k: "主管下載本部門明細報表" for k in ollama.Draft.model_fields}
    for k in ollama.CATEGORIES:
        draft[k] = {"given": "主管登入", "when": "下載本部門明細", "then": "只取得本部門資料"}
    draft.update(questions=[], priority="Should Have", severity="High", level="High", probability="Low")

    def handle(req):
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
                "prompt_eval_count": 3000,
            },
        )

    real = httpx.Client
    monkeypatch.setattr(
        ollama.httpx, "Client", lambda **kw: real(**kw, transport=httpx.MockTransport(handle))
    )
    body = {
        "title": "部門明細",
        "customer": "內部",
        "project": "報表",
        "original": original,
        "source": "Email",
    }
    doc = client.post("/api/requirements", headers=headers, json=body).json()
    path = "/api/requirements/" + doc["id"]
    res = client.post(path + "/analyze", headers=headers, json={"revision": doc["revision"]}).json()
    assert res["status"] == "Pending Review" and res["error"] is None
    assert res["ai"]["provider"] == "Ollama" and res["ai"]["model"] == ollama.MODEL + "@sha256abcdef"
    # 引文改為原文中最相關的一句，仍為逐字片段且不超過上限。
    assert res["result"]["functional"][0]["source_reference"] == key
    assert all(len(x["source_reference"]) <= 4000 for x in res["result"]["criteria"])
