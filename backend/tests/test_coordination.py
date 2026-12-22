from datetime import date, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import select
from test_requests import data as request_data
from test_work import workspace

from app import ai
from app.db import Audit, Session
from app.jira_read import today
from app.rc.coordination import overlaps


def test_decision_access_and_report(client, pm, access):
    other, admin, viewer, engineer = (
        access(org="b"),
        access("Admin"),
        access("Viewer"),
        access("Engineer"),
    )
    name = "交期協調 " + str(uuid4())
    pid = client.post("/api/plans", headers=pm, json={"name": name}).json()["id"]
    url = "/api/project-decisions"
    history = url + "?project_id=" + pid

    def member(h):
        return client.get("/api/me", headers=h).json()["id"]

    proposal = {
        "project_id": pid,
        "owner_id": member(admin),
        "question": "先交付哪個市場？",
        "options": ["日本", "新加坡"],
        "impact": "錯過區域驗收時段",
        "due": "2020-01-01",
    }

    def submit(h, **changes):
        return client.post(url, headers=h, json={**proposal, **changes})

    assert submit(viewer).status_code == submit(engineer).status_code == 403
    assert submit(other).status_code == client.get(history, headers=other).status_code == 404
    assert submit(pm, owner_id=member(other)).status_code == 404
    assert submit(pm, owner_id=member(viewer)).status_code == 422
    assert submit(pm, options=["海外", " 海外 "]).status_code == 422
    assert submit(pm, options=["僅一項"]).status_code == 422
    created = submit(pm).json()
    row = client.get(history, headers=viewer).json()[0]
    assert row["late"] and not row["can_resolve"] and not row["can_withdraw"]
    assert name not in client.get("/api/briefing", headers=other).text
    report = "/api/briefing/weekly"
    current = client.get(report, params={"project": name}, headers=admin).json()
    assert all("新加坡" in current[k] and "錯過區域驗收時段" in current[k] for k in ("zh", "en"))
    assert "Overdue" in current["en"] and "待決策 · 1" in current["zh"]
    outcome = url + "/" + created["id"] + "/outcome"

    def close(h, **changes):
        body = {"action": "resolve", "revision": 1, "choice": 0, "reason": "配合既定審查", **changes}
        return client.post(outcome, headers=h, json=body)

    assert close(pm).status_code == close(viewer).status_code == 403
    assert close(other).status_code == 404
    assert close(admin, choice=2).status_code == 422
    assert close(admin, revision=2).status_code == 409
    assert close(admin).status_code == 200
    assert close(admin).status_code == 409
    resolved = client.get(history, headers=pm).json()[0]
    assert (
        resolved["selected"] == "日本" and not resolved["late"] and resolved["closed_by"] == row["owner"]
    )
    assert not any(
        d["id"] == row["id"] for d in client.get("/api/briefing", headers=pm).json()["decisions"]
    )
    current = client.get(report, params={"project": name}, headers=pm).json()
    assert "配合既定審查" in current["en"] and "待決策 · 0" in current["zh"]
    prior = client.get(report, params={"end": str(today() - timedelta(days=1))}, headers=pm).json()
    assert "配合既定審查" not in prior["zh"]
    with Session() as s:
        events = [a for a in s.scalars(select(Audit)) if a.details.get("decision") == row["id"]]
        assert {a.action for a in events} == {"request-project-decision", "resolve-project-decision"}
        assert all("配合既定審查" not in str(a.details) for a in events)
    second = submit(pm).json()
    outcome = url + "/" + second["id"] + "/outcome"
    assert close(pm, action="withdraw", choice=None).status_code == 200
    assert close(admin).status_code == 409


def test_cross_project_view(client, access):
    h, _ = workspace(client)
    owner = client.get("/api/me", headers=h).json()["id"]

    def add(name, forecast=None):
        pid = client.post("/api/plans", headers=h, json={"name": name}).json()["id"]
        task = {
            "assignee_id": owner,
            "project_id": pid,
            "title": name + "驗收",
            "due": str(today()),
            "forecast_due": forecast,
        }
        assert client.post("/api/tasks", headers=h, json=task).is_success

    add("跨案甲")
    add("跨案乙")
    add("下月提案", str(today() + timedelta(days=25)))
    data = client.get("/api/briefing", headers=h).json()
    assert len(data["overlaps"]) == 1
    group = data["overlaps"][0]
    assert group["mine"] and {t["project"] for t in group["tasks"]} == {"跨案甲", "跨案乙"}
    assert "跨案甲" not in client.get("/api/briefing", headers=access()).text
    weekly = "/api/briefing/weekly"
    assert "需協調的跨案交期" in client.get(weekly, headers=h).json()["zh"]
    assert "跨案乙" not in client.get(weekly, params={"project": "跨案甲"}, headers=h).text


def test_week_boundaries_and_distinct_people():
    sunday = date(2026, 12, 27)

    def task(key, delta, status="doing", owner="a"):
        return SimpleNamespace(
            id=key,
            title=key,
            assignee_id=owner,
            owner="Sam",
            status=status,
            forecast_due=None,
            due=sunday + timedelta(days=delta) if delta is not None else None,
        )

    groups = {
        "x": [task("A", 0), task("B", -6), task("C", 1)],
        "y": [
            task("D", 0, owner="b"),
            task("E", -1, "done"),
            task("F", None),
            task("G", 7),
            task("H", 8),
        ],
        "z": [task("I", 0)],
    }
    portfolio = {k: k for k in groups}
    rows = overlaps(groups, portfolio, {"z": SimpleNamespace(status="paused")}, sunday, "a")
    assert len(rows) == 1 and [t["id"] for t in rows[0]["tasks"]] == ["C", "G"]


def test_bedrock_rejects_wrong_incomplete_or_ambiguous_tool():
    sample = next(iter(ai.examples()))
    result = ai.MockProvider().generate(sample)[0]
    tool = {"name": "emit_structured_analysis", "input": result.model_dump(mode="json")}

    def message(blocks, stop="tool_use"):
        return {"stopReason": stop, "output": {"message": {"role": "assistant", "content": blocks}}}

    block = {"toolUse": tool}
    assert ai.bedrock_result(message([{"text": "OK"}, block])) == result
    for bad in (
        message([]),
        message([block, block]),
        message([block], "max_tokens"),
        message([block], "end_turn"),
        message([block], "guardrail_intervened"),
        message([{"toolUse": {**tool, "name": "other"}}]),
        message([{"toolUse": {**tool, "input": {}}}]),
        {},
        None,
    ):
        with pytest.raises(ValueError, match="Bedrock"):
            ai.bedrock_result(bad)


def test_batch_preview_preserves_shared_tasks_and_external_prerequisites(client, access):
    h, _ = workspace(client)
    owner = client.get("/api/me", headers=h).json()["id"]

    def new_request(project):
        return client.post(
            "/api/requirements", headers=h, json={**request_data, "project": project}
        ).json()["id"]

    first, second, other = new_request("整合"), new_request("整合"), new_request("驗收")

    def project():
        return next(
            p for p in client.get("/api/briefing", headers=h).json()["projects"] if p["name"] == "整合"
        )

    pid = project()["project_id"]

    def task(title, rid):
        return client.post(
            "/api/tasks",
            headers=h,
            json={"assignee_id": owner, "title": title, "project_id": pid, "requirement_id": rid},
        ).json()

    a = task("合併", first)
    b = task("部署", second)
    task("共用工作", None)
    assert client.put(
        "/api/tasks/" + a["id"] + "/dependencies",
        headers=h,
        json={"requires": [b["id"]], "revision": a["revision"]},
    ).is_success
    url = "/api/briefing/release-preview"

    def preview(ids, headers=h):
        return client.post(url, headers=headers, json={"project_id": pid, "requirements": ids})

    before = project()["readiness"]
    assert preview([first], access(org="b")).status_code == 404
    assert preview([first, other]).status_code == 404
    assert preview([first, first]).status_code == 422
    assert preview([]).status_code == 422
    response = preview([first]).json()
    assert response["shared"] == response["excluded"] == response["selected"] == 1
    assert response["prerequisites"] == [{"id": b["id"], "title": "部署", "done": False}]
    assert preview([second]).json()["prerequisites"] == []
    assert preview([first, second]).json()["checks"] == before["checks"]
    assert before == project()["readiness"] and not before["ready"]
