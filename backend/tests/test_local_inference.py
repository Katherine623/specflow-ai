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
        return
    result, tin, tout = provider.generate(inputs)
    assert (tin, tout) == (37, 24)
    assert result.summary.source_reference == inputs["original"]
    assert len(result.criteria) == 5 and result.risks[0].impact == "High"
    assert all(x.review_status == "pending" for _, x in ai.items(result))
