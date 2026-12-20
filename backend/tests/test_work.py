from uuid import uuid4

from test_requests import data


def workspace(c):
    body = {
        "name": "經理",
        "organization": "產品部",
        "email": str(uuid4()) + "@example.org",
        "password": str(uuid4()),
    }
    result = c.post("/api/access/create", json=body)
    assert result.status_code == 200
    return {"Authorization": "Bearer " + result.json()["token"]}, body


def test_private_account(client, monkeypatch):
    h, body = workspace(client)
    assert client.get("/api/dashboard", headers=h).json()["total"] == 0
    assert client.get("/api/workspace", headers=h).json()["scenarios"] == {}
    assert not client.get("/api/reports", headers=h).json()["demo"]
    for path, payload in [
        ("demo/delegate", {}),
        ("repos", {"name": "org/prod"}),
        ("crm/sync", {}),
        ("meetings", {"title": "t", "mode": "Mock"}),
        ("knowledge/confluence", {"page": "13"}),
    ]:
        assert client.post("/api/" + path, headers=h, json=payload).status_code == 403
    assert client.post("/api/logout", headers=h).status_code == 200
    assert client.get("/api/me", headers=h).status_code == 401
    cred = {k: body[k] for k in ("email", "password")}
    assert client.post("/api/access/sign-in", json={**cred, "password": str(uuid4())}).status_code == 401
    assert client.post("/api/access/sign-in", json=cred).json()["token"]
    monkeypatch.setenv("APP_ENV", "production")
    assert client.post("/api/access/create", json=body).status_code == 403


def test_team_delivery(client, access):
    admin, _ = workspace(client)
    other = access("PM")
    rid = client.post("/api/requirements", headers=admin, json=data).json()["id"]
    assert client.get("/api/requirements/" + rid, headers=other).status_code == 404
    email = str(uuid4()) + "@example.org"
    invited = client.post(
        "/api/members", headers=admin, json={"name": "E", "email": email, "role": "Engineer"}
    ).json()["token"]
    form = {"email": email, "invitation": invited, "password": str(uuid4())}
    engineer = {
        "Authorization": "Bearer " + client.post("/api/access/activate", json=form).json()["token"]
    }
    assert client.post("/api/access/activate", json=form).status_code == 403
    assert client.get("/api/me", headers={"Authorization": "Bearer " + invited}).status_code == 401
    assignee = client.get("/api/me", headers=engineer).json()["id"]
    task = {"title": "申請驗收", "assignee_id": assignee, "requirement_id": rid, "due": "2000-01-01"}
    url = "/api/tasks"
    assert client.post(url, headers=engineer, json=task).status_code == 403
    assert client.post(url, headers=other, json=task).status_code == 404
    saved = client.post(url, headers=admin, json=task).json()
    tid = saved["id"]
    path = url + "/" + tid
    assert client.get(path + "/history", headers=other).status_code == 404
    assert client.get(url, headers=engineer).json()["summary"]["overdue"] == 1
    assert client.patch(path, headers=engineer, json={"revision": 1, "due": None}).status_code == 403
    assert (
        client.patch(path, headers=engineer, json={"revision": 1, "status": "blocked"}).status_code
        == 422
    )
    assert (
        client.patch(
            path, headers=engineer, json={"revision": 1, "status": "blocked", "comment": "等測試資料"}
        ).status_code
        == 200
    )
    assert client.patch(path, headers=admin, json={"revision": 1, "status": "done"}).status_code == 409
    assert (
        client.patch(path, headers=admin, json={"revision": 2, "comment": "完成補件"}).status_code == 200
    )
    assert (
        client.patch(path, headers=engineer, json={"revision": 3, "status": "done"}).status_code == 200
    )
    assert client.get(url, headers=admin).json()["summary"]["overdue"] == 0
    assert len(client.get(path + "/history", headers=engineer).json()) == 4
    assert client.get("/api/requirements/" + rid, headers=admin).json()["status"] == "Draft"
    assert client.patch(path, headers=admin, json={"revision": 4, "status": "doing"}).status_code == 200
