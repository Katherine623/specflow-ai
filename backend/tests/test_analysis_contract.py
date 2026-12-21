"""離線檢查 Responses 請求契約，範例內容由本機規則提供。"""

import json
from contextlib import nullcontext
from types import SimpleNamespace

import openai
import pytest

from app import ai


def test_openai_structured_contract_offline(monkeypatch):
    def parse(**kwargs):
        assert not kwargs["store"] and kwargs["text_format"] is ai.Result
        assert kwargs["instructions"] and kwargs["model"] == "offline-contract"
        result, *_ = ai.MockProvider().generate(json.loads(kwargs["input"]))
        return SimpleNamespace(
            status="completed",
            output_parsed=result,
            usage=SimpleNamespace(input_tokens=0, output_tokens=0),
        )

    stub = SimpleNamespace(responses=SimpleNamespace(parse=parse))
    monkeypatch.setattr(openai, "OpenAI", lambda **_: nullcontext(stub))
    monkeypatch.setenv("OPENAI_MODEL", "offline-contract")
    provider = ai.OpenAIProvider()
    examples = ai.examples()[:2]
    questions, criteria = set(), set()
    for item in examples:
        sample = item.pop("sample")
        result, *_ = provider.generate(item)
        ai.validate(result, item)
        questions.add(result.questions[0].content)
        clarified = {**item, "answers": {result.questions[0].content: sample}}
        updated, *_ = provider.generate(clarified)
        ai.validate(updated, clarified)
        assert updated.criteria[-1].source_reference == sample
        criteria.add(updated.criteria[-1].content)
    assert len(questions) == len(criteria) == 2
    stub.responses.parse = lambda **_: SimpleNamespace(status="incomplete", output_parsed=None)
    with pytest.raises(ValueError, match="No structured response"):
        provider.generate(item)
