import pytest
from sqlalchemy import select

from app import ai, jira
from app.db import Issue, Session


@pytest.mark.parametrize("scenario", ["success", "timeout", "lost", "failure", "forbidden"])
def test_jira(client, pm, scenario):
    sample = ai.examples()[0]
    answer = sample.pop("sample")
    doc = client.post("/api/requirements", headers=pm, json=sample).json()
    url = "/api/requirements/" + doc["id"]

    def call(path="/jira", status=200, **fields):
        nonlocal doc
        res = client.post(
            url + path, headers=pm, json=dict(revision=doc["revision"], confirm=True, **fields)
        )
        assert res.status_code == status, res.text
        if status == 200:
            doc = res.json()

    call(status=409)
    call("/analyze")
    call("/analyze", answers={"Q-1": answer})
    call("/decision?approve=true")
    preview = client.get(url + "/preview", headers=pm).json()
    assert jira.payload(preview, "1")["fields"]["description"]["type"] == "doc"
    assert (
        client.post(
            url + "/jira", headers=pm, json={"revision": doc["revision"], "confirm": False}
        ).status_code
        == 422
    )
    call(scenario=scenario)
    if scenario in ("timeout", "lost"):
        assert doc["status"] == "Jira Unknown"
        call(status=409)
        call("/reconcile")
        if scenario == "timeout":
            assert doc["status"] == "Jira Unknown"
            call("/reconcile", verified_absent=True)
    if scenario in ("timeout", "failure", "forbidden"):
        assert doc["status"] == "Jira Failed"
        call()
    assert doc["status"] == "Jira Created" and doc["issue"]["key"].startswith("MOCK")
    call(status=409)
    with Session() as s:
        assert (
            len(s.scalars(select(Issue).where(Issue.version_id == doc["issue"]["version_id"])).all())
            == 1
        )
