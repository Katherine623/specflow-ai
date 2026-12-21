from test_requests import data
from test_work import workspace


def test_private_brief_and_week(client, access):
    h, _ = workspace(client)
    other = access(org="b")

    def read():
        return client.get("/api/briefing", headers=h).json()

    assert not read()["projects"]
    assert not client.get("/api/briefing/weekly", headers=h).json()["has_data"]
    assert client.get("/api/briefing").status_code == 401
    project = "Private delivery test"
    r = client.post("/api/requirements", json={**data, "project": project}, headers=h).json()
    p = read()["projects"][0]
    assert p["units"] == 0 and p["accepted"] == 0 and p["name"] == project
    assert project not in client.get("/api/briefing", headers=other).text
    assert (
        client.get("/api/briefing/weekly", params={"project": project}, headers=other).status_code == 404
    )
    owner = client.get("/api/me", headers=h).json()["id"]
    task = {"requirement_id": r["id"], "title": "Fix checks", "assignee_id": owner, "due": "2020-01-01"}
    tid = client.post("/api/tasks", headers=h, json=task).json()["id"]
    client.post("/api/tasks", headers=h, json={**task, "title": "Document", "due": None})
    view = read()
    assert view["items"][0]["late"] and view["items"][0]["url"].endswith(tid)
    assert view["projects"][0]["risk"] == "High" and len(view["items"]) == 1
    url = "/api/tasks/" + tid
    assert client.patch(url, headers=h, json={"revision": 1, "status": "doing"}).status_code == 200
    assert read()["items"][0]["progress"]
    client.patch(url, headers=h, json={"revision": 2, "status": "done"})
    p = read()["projects"][0]
    assert (p["finished"], p["units"], p["waiting"], p["accepted"]) == (1, 2, 0, 0)
    weekly = client.get("/api/briefing/weekly", headers=h, params={"project": project}).json()
    assert "完成 1 項任務" in weekly["zh"] and "Completed tasks: 1" in weekly["en"]
    assert project in weekly["en"] and project in weekly["zh"]
    assert project not in client.get("/api/briefing/weekly", headers=other).text


def test_brief_task_and_approval_separate(client):
    h, _ = workspace(client)
    own = client.get("/api/me", headers=h).json()["id"]
    req = client.post("/api/requirements", headers=h, json=data).json()
    t = {"title": "Hand over", "assignee_id": own, "requirement_id": req["id"]}
    tid = client.post("/api/tasks", headers=h, json=t).json()["id"]
    client.patch("/api/tasks/" + tid, headers=h, json={"revision": 1, "status": "done"})
    client.post("/api/tasks", headers=h, json={**t, "title": "Independent", "requirement_id": None})
    resp = client.get("/api/briefing", headers=h).json()
    assert len(resp["items"]) == 2 and len(resp["projects"]) == 1
    p = resp["projects"][0]
    assert p["finished"] == p["units"] == p["waiting"] == 1 and p["accepted"] == 0
    assert p["url"] == "/uat?rid=" + req["id"]


def test_clarification_one_item_per_request(client):
    h, _ = workspace(client)
    doc = client.post("/api/requirements", headers=h, json=data).json()
    resp = client.post(
        "/api/requirements/" + doc["id"] + "/analyze", headers=h, json={"revision": doc["revision"]}
    )
    assert resp.status_code == 200
    view = client.get("/api/briefing", headers=h).json()
    assert len(view["items"]) == 1 and view["items"][0]["confirm"]
    assert view["items"][0]["action"] == "clarify"
    assert view["projects"][0]["total"] == 1
