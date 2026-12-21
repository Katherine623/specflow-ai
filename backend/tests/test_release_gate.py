from datetime import timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from test_delivery import sync_case
from test_rc import confirm
from test_requests import data

from app.db import Session, now
from app.rc.models import Repo
from app.rc.readiness import ci_evidence, evaluate


def success(**values):
    return {
        "id": 12,
        "name": "build",
        "sha": "new",
        "attempt": 1,
        "status": "completed",
        "result": "success",
        "started": now().isoformat(),
        "jobs": [{"result": "success"}],
        **values,
    }


def evidence(runs, mode="Mock"):
    return ci_evidence(
        SimpleNamespace(data={"runs": runs}, mode=mode), "new", now() - timedelta(days=30)
    )


@pytest.mark.parametrize(
    ("run", "reason"),
    [
        (success(result="failure"), "failure"),
        (success(status="in_progress"), "pending"),
        (success(attempt=2, result="cancelled"), "failure"),
        (success(started=(now() - timedelta(days=31)).isoformat()), "expired"),
        (success(jobs=[]), "unknown"),
        (success(partial_jobs=True), "unknown"),
        (success(jobs=[{"result": "failure"}]), "failure"),
    ],
)
def test_ci_never_promotes_non_success(run, reason):
    assert evidence([success(id=1), run, success(sha="old", id=200)]) == [reason]
    assert evidence([run, success(id=1)]) == [reason]


def test_ci_rerun_and_required_workflows(monkeypatch):
    monkeypatch.delenv("GITHUB_REQUIRED_WORKFLOWS", raising=False)
    assert evidence([success(sha="old")]) == ["missing"]
    assert evidence([success(), success(attempt=2, result="failure")]) == ["failure"]
    assert "missing_policy" in evidence([success()], "Live")
    monkeypatch.setenv("GITHUB_REQUIRED_WORKFLOWS", "build,tests")
    assert "missing" in evidence([success()], "Live")
    assert evidence([success(), success(name="tests")], "Live") == ["success", "success"]


@pytest.mark.parametrize(
    "gap",
    [
        "ci_failed",
        "ci_unverified",
        "uat",
        "defect",
        "revalidate",
        "stale",
        "jira_stale",
        "github_sync_error",
        "github_stale",
        "unknown_gap",
    ],
)
def test_jira_done_not_ready(gap):
    row = {
        "approved": True,
        "stage": "done",
        "status": "Jira Created",
        "rid": "R",
        "gaps": [gap],
        "sit": "Passed",
        "uat": "Passed",
    }
    gate = evaluate([row], [], SimpleNamespace(rollback_confirmed=True), "Alex")
    assert not gate["ready"] and gate["checks"][0]["rid"] == "R"


def test_whole_project_release_and_revalidation(client, pm, access):
    project = "驗證交付 " + str(uuid4())[:8]
    doc = client.post("/api/requirements", headers=pm, json=dict(data, project=project)).json()
    url = "/api/requirements/" + doc["id"]
    for step in ("analyze", "analyze", "decision?approve=true", "jira"):
        payload = {"revision": doc["revision"], "confirm": True, "answers": {"Q-1": "僅限主管"}}
        doc = client.post(url + "/" + step, headers=pm, json=payload).json()
    sync_case(client, pm, (url, doc), "done")
    rid = doc["id"]
    target = {"requirement_id": rid, "version_id": doc["issue"]["version_id"]}

    def operation(step, **values):
        return client.post("/api/quality/" + step, headers=pm, json={**target, **values})

    def current():
        projects = client.get("/api/briefing", headers=pm).json()["projects"]
        return next(p for p in projects if p["name"] == project)

    def gate():
        p = current()
        q = client.get("/api/quality/" + rid, headers=pm).json()
        assert q["ready"] == p["readiness"]["ready"]
        assert q["readiness"]["checks"] == p["readiness"]["checks"]
        return p["readiness"]

    def publish():
        return operation("release", name="v1", confirm=True).status_code

    def reasons():
        return [x["reason"] for x in gate()["checks"] if x["state"] != "ready"]

    assert "missing_code" in reasons() and publish() == 409
    repo = client.post(
        "/api/repos", headers=pm, json={"name": "example/release", "reference": doc["issue"]["key"]}
    ).json()["id"]
    confirm(client, pm, repo)

    def replace(**patch):
        with Session() as s:
            r = s.get(Repo, repo)
            before = r.data
            r.data = {**before, **patch}
            s.commit()
            return before

    original = replace(runs=[])
    assert "ci_unverified" in reasons()
    replace(runs=[dict(original["runs"][0], result="failure")])
    assert gate()["state"] == "blocked" and "ci_failed" in reasons()
    replace(**original)
    ids = operation("plans").json()["created"]
    assert operation("confirm", ids=ids, confirm=True).status_code == 200
    for case in ids:
        assert (
            operation(
                "run",
                case_id=case,
                status="Passed",
                actual="符合驗收",
                evidence="QA",
                environment="sandbox",
            ).status_code
            == 200
        )
    for phase in ("SIT", "UAT"):
        assert "uat" in reasons() and publish() == 409
        assert (
            operation(
                "sign", phase=phase, status="Passed", confirm=True, comment="驗證", evidence="QA"
            ).status_code
            == 200
        )
    assert reasons() == ["owner", "rollback"]
    members = client.get("/api/tasks", headers=pm).json()["members"]
    owner = next(x for x in members if x["role"] == "PM")
    plan = {"name": project, "project_id": current()["project_id"], "owner_id": owner["id"]}
    response = client.post("/api/plans", headers=pm, json=plan).json()
    assert reasons() == ["rollback"] and publish() == 409
    plan.update(revision=response["revision"], rollback_confirmed=True)
    assert client.post("/api/plans", headers=pm, json=plan).status_code == 200
    assert gate()["state"] == "ready" and len(gate()["checks"]) == 10
    replace(pulls=[dict(original["pulls"][0], sha="f" * 40)])
    assert "missing_code" in reasons() and publish() == 409
    replace(**original)
    assert publish() == 200
    assert (
        client.post(
            "/api/quality/release",
            headers=access("Viewer"),
            json={**target, "name": "v2", "confirm": True},
        ).status_code
        == 403
    )
    extra = client.post(
        "/api/requirements", headers=pm, json=dict(data, project=project, title="分支需求")
    ).json()
    assert gate()["checks"][0]["rid"] == extra["id"] and publish() == 409
    revised = client.get(url, headers=pm).json()
    result = client.put(
        url,
        headers=pm,
        json={**revised["input"], "original": "需加入授權管理", "revision": revised["revision"]},
    )
    assert result.status_code == 200
    assert "revalidate" in reasons() and publish() == 409
