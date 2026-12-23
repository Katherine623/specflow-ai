import time
from datetime import timedelta
from secrets import token_urlsafe
from uuid import uuid4

import pytest
from fastapi import HTTPException
from test_requests import data

from app import auth
from app.db import Member, Org, Session, User, now
from app.rc import guard


@pytest.fixture(autouse=True)
def fresh_limits():
    guard.logins.clear()
    guard.traffic.clear()
    yield
    guard.logins.clear()
    guard.traffic.clear()


def bearer(token):
    return {"Authorization": "Bearer " + token}


def exchange(client, token):
    return client.post("/api/access/token", json={"token": token})


def workspace(client):
    body = {
        "name": "Owner",
        "organization": "Delivery",
        "email": f"{uuid4()}@example.org",
        "password": str(uuid4()),
    }
    return bearer(client.post("/api/access/create", json=body).json()["token"])


def invite(client, admin, role="Engineer"):
    email = f"{uuid4()}@example.org"
    body = {"name": "Member " + email[:6], "email": email, "role": role}
    return email, client.post("/api/members", headers=admin, json=body).json()["token"]


def member_id(code):
    with Session() as s:
        return s.query(Member).filter_by(token_hash=auth.digest(code)).one().id


def primary_admin(client, monkeypatch):
    key = token_urlsafe(32)
    monkeypatch.setattr(auth, "DEMO", False)
    monkeypatch.setenv("ADMIN_TOKEN", key)
    with Session() as s:
        auth.bootstrap(s)
    return key, bearer(exchange(client, key).json()["token"])


def test_access_tokens_become_sessions(client, monkeypatch):
    key = token_urlsafe(32)
    monkeypatch.setattr(auth, "DEMO", False)
    monkeypatch.setenv("ADMIN_TOKEN", key)
    with Session() as s:
        auth.bootstrap(s)
    assert client.get("/api/me", headers=bearer(key)).status_code == 401
    for wrong in ["", "short", key + "x", "y" * 48]:
        failed = exchange(client, wrong)
        assert failed.status_code == 401 and failed.json()["detail"] == "Invalid access token"
    admin = bearer(exchange(client, key).json()["token"])
    assert client.get("/api/me", headers=admin).json()["slug"] == "primary"

    email, code = invite(client, admin, "PM")
    mid = member_id(code)
    assert client.get("/api/me", headers=bearer(code)).status_code == 401
    member = bearer(exchange(client, code).json()["token"])
    assert client.get("/api/me", headers=member).json()["role"] == "PM"
    listed = {x["id"]: x for x in client.get("/api/members", headers=admin).json()}
    root = next(k for k, x in listed.items() if x["name"] == "Administrator")
    assert listed[mid]["pending"]
    assert not listed[root]["pending"] and not listed[mid]["disabled"]

    issued = time.time()
    monkeypatch.setattr(auth.time, "time", lambda: issued + 72 * 3600 + 5)
    expired = exchange(client, code)
    assert expired.status_code == 403 and expired.json()["detail"] == "Invitation expired"
    form = {"email": email, "invitation": code, "password": str(uuid4())}
    assert client.post("/api/access/activate", json=form).json()["detail"] == "Invitation expired"
    assert exchange(client, key).status_code == 200

    fresh = client.post(f"/api/members/{mid}/invite", headers=admin)
    assert fresh.status_code == 200 and fresh.json()["token"] != code
    assert exchange(client, code).status_code == 401
    assert exchange(client, fresh.json()["token"]).status_code == 200
    activated = client.post("/api/access/activate", json={**form, "invitation": fresh.json()["token"]})
    assert activated.status_code == 200
    for target in (mid, root):
        assert client.post(f"/api/members/{target}/invite", headers=admin).status_code == 409
    pm = bearer(activated.json()["token"])
    assert client.post(f"/api/members/{mid}/invite", headers=pm).status_code == 403


def test_new_code_or_activation_ends_sessions_from_old_code(client, monkeypatch):
    _, admin = primary_admin(client, monkeypatch)
    for finish in ("reissue", "activate"):
        email, code = invite(client, admin, "PM")
        mid = member_id(code)
        leaked = bearer(exchange(client, code).json()["token"])
        assert client.post("/api/requirements", headers=leaked, json=data).status_code == 201
        if finish == "reissue":
            assert client.post(f"/api/members/{mid}/invite", headers=admin).status_code == 200
        else:
            form = {"email": email, "invitation": code, "password": str(uuid4())}
            owner = bearer(client.post("/api/access/activate", json=form).json()["token"])
            assert client.post("/api/requirements", headers=owner, json=data).status_code == 201
        assert client.get("/api/me", headers=leaked).status_code == 401
        assert client.post("/api/requirements", headers=leaked, json=data).status_code == 401


def test_codes_without_issue_time_use_member_age(client):
    email, code = invite(client, workspace(client))
    mid = member_id(code)
    legacy = token_urlsafe(36)
    with Session() as s:
        m = s.get(Member, mid)
        m.token_hash = auth.digest(legacy)
        m.created_at = now() - timedelta(hours=73)
        s.commit()
    form = {"email": email, "invitation": legacy, "password": str(uuid4())}
    assert client.post("/api/access/activate", json=form).json()["detail"] == "Invitation expired"
    with Session() as s:
        s.get(Member, mid).created_at = now() - timedelta(hours=1)
        s.commit()
    assert client.post("/api/access/activate", json=form).status_code == 200


def test_disabled_members_lose_every_access(client, access):
    admin = workspace(client)
    email, code = invite(client, admin)
    assert exchange(client, code).status_code == 401
    password = str(uuid4())
    form = {"email": email, "invitation": code, "password": password}
    engineer = bearer(client.post("/api/access/activate", json=form).json()["token"])
    sign_in = {"email": email, "password": password}
    second = bearer(client.post("/api/access/sign-in", json=sign_in).json()["token"])
    mid = client.get("/api/me", headers=engineer).json()["id"]
    own = client.get("/api/me", headers=admin).json()["id"]
    waiting_email, waiting = invite(client, admin, "PM")
    waiting_id = member_id(waiting)

    assert client.delete(f"/api/members/{mid}", headers=engineer).status_code == 403
    assert client.delete(f"/api/members/{mid}", headers=access("Admin")).status_code == 404
    refused = client.delete(f"/api/members/{own}", headers=admin)
    assert refused.status_code == 409 and refused.json()["detail"] == "Cannot disable yourself"
    removed = client.delete(f"/api/members/{mid}", headers=admin)
    assert removed.status_code == 200
    assert {k: removed.json()[k] for k in ("role", "disabled", "pending")} == {
        "role": "Engineer",
        "disabled": True,
        "pending": False,
    }
    for session in (engineer, second):
        assert client.get("/api/me", headers=session).status_code == 401
    assert client.post("/api/access/sign-in", json=sign_in).status_code == 401
    assert client.delete(f"/api/members/{mid}", headers=admin).json()["disabled"]
    changed = client.patch(f"/api/members/{mid}", headers=admin, json={"role": "Admin"})
    assert changed.status_code == 409 and changed.json()["detail"] == "Member disabled"
    assert client.post(f"/api/members/{mid}/invite", headers=admin).status_code == 409
    task = {"title": "Handover", "assignee_id": mid}
    assert client.post("/api/tasks", headers=admin, json=task).status_code == 422
    team = {x["id"]: x for x in client.get("/api/tasks", headers=admin).json()["members"]}
    assert team[mid]["disabled"] and team[mid]["role"] == "Viewer" and not team[own]["disabled"]
    with Session() as s:
        stored = s.get(Member, mid)
        for gate in (auth.writer, auth.admin):
            with pytest.raises(HTTPException):
                gate(stored)

    listed = {x["id"]: x for x in client.get("/api/members", headers=admin).json()}
    assert listed[waiting_id]["pending"] and not listed[own]["pending"]
    assert client.delete(f"/api/members/{waiting_id}", headers=admin).json()["disabled"]
    late = {"email": waiting_email, "invitation": waiting, "password": password}
    assert client.post("/api/access/activate", json=late).status_code == 403
    listed = {x["id"]: x for x in client.get("/api/members", headers=admin).json()}
    assert listed[mid]["disabled"] and listed[waiting_id]["role"] == "PM"
    assert not listed[waiting_id]["pending"]


def test_workspace_owner_cannot_be_disabled(client, monkeypatch):
    key = token_urlsafe(32)
    monkeypatch.setattr(auth, "DEMO", False)
    monkeypatch.setenv("ADMIN_TOKEN", key)
    with Session() as s:
        auth.bootstrap(s)
        org = s.query(Org).filter_by(slug="primary").one()
        root = s.query(Member).join(User).filter(User.email == auth.ROOT_EMAIL).one()
        helper = User(name="Second admin", email=f"{uuid4()}@example.org")
        s.add(helper)
        s.flush()
        s.add(
            Member(
                organization_id=org.id,
                user_id=helper.id,
                role="Admin",
                token_hash=auth.digest(key[::-1]),
            )
        )
        s.commit()
        root_id = root.id
    second = bearer(exchange(client, key[::-1]).json()["token"])
    blocked = client.delete(f"/api/members/{root_id}", headers=second)
    assert blocked.status_code == 409
    assert (
        client.get("/api/me", headers=bearer(exchange(client, key).json()["token"])).status_code == 200
    )


def test_login_and_request_limits(client, monkeypatch):
    attempt = {"token": "z" * 40}
    for _ in range(20):
        assert client.post("/api/access/token", json=attempt).status_code == 401
    assert client.post("/api/access/token", json=attempt).status_code == 429
    assert (
        client.post("/api/access/sign-in", json={"email": "a@b.co", "password": "p" * 12}).status_code
        == 429
    )
    elsewhere = {"X-Forwarded-For": "203.0.113.9, 198.51.100.20"}
    assert client.post("/api/access/token", json=attempt, headers=elsewhere).status_code == 401
    # 一般流量填滿自己的計數器，也不會清掉登入次數紀錄。
    for n in range(guard.traffic.capacity + 10):
        guard.traffic.exceeded(("token", n), 600, time.monotonic())
    assert client.post("/api/access/token", json=attempt).status_code == 429

    monkeypatch.setenv("API_IP_REQUESTS_PER_MINUTE", "5")
    rotating = [
        client.get(
            "/api/me", headers={"X-Forwarded-For": "203.0.113.50", "Authorization": f"Bearer t{n}"}
        ).status_code
        for n in range(6)
    ]
    assert rotating == [401] * 5 + [429]
    assert client.get("/api/me", headers={"X-Forwarded-For": "203.0.113.51"}).status_code == 401
