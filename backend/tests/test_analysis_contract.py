"""離線檢查 Responses 請求契約，範例內容由本機規則提供。"""

import json
from contextlib import nullcontext
from types import SimpleNamespace

import openai
import pytest

from app import ai


def test_openai_structured_contract_offline(monkeypatch):
    calls = []

    def create(**kwargs):
        calls.append(kwargs)
        assert not kwargs["store"] and kwargs["model"] == "offline-contract" and kwargs["instructions"]
        assert kwargs["text"]["format"]["type"] == "json_schema" and kwargs["text"]["format"]["strict"]
        assert kwargs["max_output_tokens"] == 16000
        result, *_ = ai.MockProvider().generate(json.loads(kwargs["input"]))
        return SimpleNamespace(
            status="completed",
            output_text=result.model_dump_json(),
            output=[],
            model="offline-contract-2026-01-01",
            usage=SimpleNamespace(input_tokens=0, output_tokens=0),
        )

    stub = SimpleNamespace(responses=SimpleNamespace(create=create))
    monkeypatch.setattr(openai, "OpenAI", lambda **_: nullcontext(stub))
    monkeypatch.setenv("OPENAI_MODEL", "offline-contract")
    monkeypatch.delenv("OPENAI_MAX_OUTPUT_TOKENS", raising=False)
    provider = ai.OpenAIProvider()
    examples = ai.examples()[:2]
    questions, criteria = set(), set()
    for item in examples:
        sample = item.pop("sample")
        result, *_ = provider.generate(item)
        ai.validate(result, item)
        assert provider.trace["model"] == "offline-contract-2026-01-01"
        assert provider.trace["raw"] == json.loads(result.model_dump_json())
        questions.add(result.questions[0].content)
        clarified = {**item, "answers": {result.questions[0].content: sample}}
        updated, *_ = provider.generate(clarified)
        ai.validate(updated, clarified)
        assert updated.criteria[-1].source_reference == sample
        criteria.add(updated.criteria[-1].content)
    assert len(questions) == len(criteria) == 2 and len(calls) == 4


def test_truncated_output_keeps_raw_text_and_usage(monkeypatch):
    """輸出截斷時，原始文字與用量仍留在 trace，供分析紀錄保存。"""
    truncated = SimpleNamespace(
        status="incomplete",
        output_text='{"summary": {"id": "SUM"',
        output=[],
        model="offline-contract",
        usage=SimpleNamespace(input_tokens=120, output_tokens=4096),
    )
    seen = []

    def create(**kwargs):
        seen.append(kwargs["max_output_tokens"])
        return truncated

    stub = SimpleNamespace(responses=SimpleNamespace(create=create))
    monkeypatch.setattr(openai, "OpenAI", lambda **_: nullcontext(stub))
    monkeypatch.setenv("OPENAI_MODEL", "offline-contract")
    monkeypatch.setenv("OPENAI_MAX_OUTPUT_TOKENS", "999999")
    provider = ai.OpenAIProvider()
    with pytest.raises(ai.AnalysisError) as error:
        provider.generate(ai.examples()[0])
    assert error.value.code == "output_incomplete" and seen == [32000]
    assert provider.trace["raw"] == truncated.output_text
    assert (provider.trace["input_tokens"], provider.trace["output_tokens"]) == (120, 4096)
    refusal = SimpleNamespace(
        status="completed",
        output_text="",
        output=[SimpleNamespace(content=[SimpleNamespace(type="refusal", refusal="Not allowed")])],
        model="offline-contract",
        usage=None,
    )
    stub.responses.create = lambda **_: refusal
    with pytest.raises(ai.AnalysisError) as error:
        provider.generate(ai.examples()[0])
    assert error.value.code == "output_refused" and provider.trace["raw"] == {"refusal": "Not allowed"}
