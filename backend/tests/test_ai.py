import pytest
from sqlalchemy import select
from test_requests import data

from app import ai
from app.db import Analysis, Session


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
