from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app import ai, jira
from app.db import Issue, Session, Version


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
    errors = {
        "success": None,
        "timeout": "Jira response uncertain",
        "lost": "Jira response uncertain",
        "failure": "Jira request failed",
        "forbidden": "Jira permission denied",
    }
    assert doc["error"] == errors[scenario]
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
    assert doc["status"] == "Jira Created"
    assert doc["issue"]["key"] == f"SPEC-{doc['number'] * 100 + doc['version']}"
    call(status=409)
    with Session() as s:
        assert (
            len(s.scalars(select(Issue).where(Issue.version_id == doc["issue"]["version_id"])).all())
            == 1
        )


def test_reserved_labels(client, pm):
    sample = ai.examples()[0]
    sample.pop("sample")
    doc = client.post("/api/requirements", headers=pm, json=sample).json()
    url = "/api/requirements/" + doc["id"]
    doc = client.post(url + "/analyze", headers=pm, json={"revision": doc["revision"]}).json()
    body = doc["result"]
    body["jira"]["labels"] = ["specflow", "sf-12345678"]
    res = client.patch(url + "/review", headers=pm, json={"revision": doc["revision"], "result": body})
    assert res.status_code == 422 and res.json()["detail"] == "Labels starting with sf- are reserved"
    with Session() as s:
        v = s.scalar(
            select(Version).where(Version.requirement_id == doc["id"], Version.number == doc["version"])
        )
        v.result = {**v.result, "jira": {**v.result["jira"], "labels": ["specflow", "SF-legacy"]}}
        s.commit()
        marker = "sf-" + v.id
    preview = client.get(url + "/preview", headers=pm).json()
    assert preview["labels"] == ["specflow", marker] and preview["marker"] == marker


def test_issue_keys_never_collide():
    def key(number, version):
        return jira.mock_key(SimpleNamespace(number=number, version=version))

    assert key(5, 3) == "SPEC-503" and key(12, 99) == "SPEC-1299"
    assert key(5, 103) != key(6, 3) and key(1, 1100) != key(2, 100)
    keys = {key(n, v) for n in range(1, 61) for v in range(1, 1201)}
    assert len(keys) == 60 * 1200
