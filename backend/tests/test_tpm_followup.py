from uuid import uuid4

from test_owner_nova import owner
from test_requests import data

from app.db import Session
from app.rc.models import Document


def test_private_action_to_board(client, pm, access):
    admin, outsider, viewer = access("Admin"), access(org="b"), access("Viewer")
    me = client.get("/api/me", headers=pm).json()["id"]
    pid = "北區入口 " + str(uuid4())
    project = client.post("/api/plans", headers=pm, json={"name": pid}).json()["id"]
    response = client.post(
        "/api/meetings",
        headers=pm,
        json={
            "title": "內部會議",
            "project": pid,
            "mode": "Manual",
            "notes": "決議：不公開的廠商價格。\n待辦：問廠商報價。\n待辦：追蹤報價。\n待辦：其他。",
        },
    )
    mid = response.json()["id"]
    path = f"/api/meetings/{mid}/actions/"
    request = {"title": "確認範圍", "assignee_id": me, "due": "2027-02-07", "confirm": True}

    def post(h=pm, index=0, body=None):
        return client.post(path + str(index) + "/task", headers=h, json=body or request)

    for h in (admin, outsider):
        assert post(h).status_code == 404
    assert post(viewer).status_code == 403
    assert post(index=-1).status_code == 404
    assert post(body={**request, "confirm": False}).status_code == 422
    assert post(body={**request, "detail": "不允許的文字"}).status_code == 422
    for role, status in [(viewer, 422), (outsider, 404)]:
        uid = client.get("/api/me", headers=role).json()["id"]
        assert post(body={**request, "assignee_id": uid}).status_code == status
    before = client.get("/api/tasks", headers=pm).json()["tasks"]
    created = post().json()
    assert post().json() == created
    tasks = client.get("/api/tasks", headers=admin).json()["tasks"]
    assert len(tasks) == len(before) + 1
    row = next(x for x in tasks if x["id"] == created["id"])
    assert row["project_id"] == project and row["project"] == pid
    assert row["title"] == "確認範圍" and not row["detail"]
    assert mid not in str(row) and "廠商" not in str(row)
    assert client.patch(path + "0?status=Done", headers=pm).status_code == 409
    tid = created["id"]
    assert (
        client.patch("/api/tasks/" + tid, headers=pm, json={"revision": 1, "status": "done"}).status_code
        == 200
    )
    linked = {"task_id": tid, "confirm": True}
    assert post(index=1, body=linked).json() == created
    assert len(client.get("/api/tasks", headers=pm).json()["tasks"]) == len(tasks)
    result = client.get("/api/meetings", headers=pm, params={"project": pid}).json()[0]
    assert [a["status"] for a in result["summary"]["actions"]] == ["Done", "Done", "Open"]
    assert "追蹤報價" not in result["summary"]["mail"]
    assert mid not in client.get("/api/meetings", headers=admin).text
    plain = client.post("/api/tasks", headers=pm, json={"title": "其他", "assignee_id": me}).json()
    assert post(index=2, body={**linked, "task_id": plain["id"]}).status_code == 422
    assert post(index=1, body={**linked, "task_id": plain["id"]}).status_code == 409
    with Session() as s:
        x = s.get(Document, mid)
        x.active = False
        s.commit()
    assert post(index=2).status_code == 404


def test_daily_decision_and_matching_task(client, pm, access, monkeypatch):
    me = client.get("/api/me", headers=pm).json()["id"]
    admin = client.get("/api/me", headers=access("Admin")).json()
    name = "配額治理 " + str(uuid4())
    req = client.post("/api/requirements", headers=pm, json={**data, "project": name}).json()
    rid = req["id"]
    board = client.get("/api/tasks", headers=pm).json()
    pid = next(i for i, p in board["projects"].items() if p == name)

    def task(title, uid, due):
        return client.post(
            "/api/tasks",
            headers=pm,
            json={"title": title, "assignee_id": uid, "due": due, "requirement_id": rid},
        ).json()["id"]

    late = task("先確認名額", admin["id"], "2020-01-01")
    future = task("等下週設備", me, "2098-01-01")
    assert (
        client.patch(
            "/api/tasks/" + future,
            headers=pm,
            json={"revision": 1, "status": "blocked", "comment": "尚未送達"},
        ).status_code
        == 200
    )
    q = "本週可否交付？"
    dec = client.post(
        "/api/project-decisions",
        headers=pm,
        json={
            "project_id": pid,
            "owner_id": me,
            "question": q,
            "options": ["先開放內部", "延後上線"],
            "impact": "上線日",
            "due": board["today"],
        },
    ).json()
    info = client.get("/api/briefing", headers=pm).json()
    row = next(x for x in info["items"] if x["id"] == rid)
    assert row["next_task"] == "先確認名額" and row["owner"] == admin["name"]
    assert row["due"] == "2020-01-01" and row["url"] == "/tasks?task=" + late
    assert row["action"] == "late"

    def ask(question, **extra):
        return client.post(
            "/api/copilot", headers=pm, json={"question": question, "project": name, **extra}
        ).json()

    for question in ("今天要處理什麼？", "我的待決策", "Pending decisions"):
        found = ask(question)["sources"][0]
        assert found["label"] == q and dec["id"] in found["url"]
    assert not ask("今天要處理什麼？", project="缺少的專案")["sources"]
    assert not ask("待決策", rid=rid)["sources"]
    for phrase in ("指派給我的任務", "我的未完成任務", "What are my open tasks?"):
        assert [i["label"] for i in ask(phrase)["sources"]] == ["等下週設備"]
    assert not ask("我的任務有哪些逾期？")["sources"]
    owner(monkeypatch)
    facts = client.post(
        "/api/advice/preview", headers=pm, json={"kind": "focus", "project": name}
    ).json()["context"]
    assert facts["priorities"][0]["title"] == q
    assert facts["priorities"][1]["next_task"] == "先確認名額"
    assert "assignee_id" not in str(facts)

    # 同一需求的另一項任務受阻。今天要跟誰確認、應開哪張任務，必須一致。
    today = board["today"]
    for revision, deadline in enumerate([today, "2097-01-01", "2098-01-01"], 1):
        response = client.patch(
            "/api/tasks/" + late, headers=pm, json={"revision": revision, "due": deadline}
        )
        assert response.status_code == 200
        brief = client.get("/api/briefing", headers=pm).json()
        row = next(x for x in brief["items"] if x["id"] == rid)
        summary = next(x for x in brief["projects"] if x["name"] == name)
        assert summary["nearest"] == deadline
        assert row["blocked"]
        if deadline == today:
            assert row["next_task"] == "先確認名額" and row["owner"] == admin["name"]
            assert row["url"] == "/tasks?task=" + late
            assert row["due"] == today and row["today"] and row["action"] == "task"
        else:
            assert row["next_task"] == "等下週設備" and row["url"] == "/tasks?task=" + future
            assert row["due"] == "2098-01-01" and not row["today"] and row["action"] == "blocked"
