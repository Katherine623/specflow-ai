from sqlalchemy import inspect

from app import auth
from app.db import engine


def test_tables():
    from app.db import Base

    Base.metadata.create_all(engine)
    assert len(inspect(engine).get_table_names()) >= 19


def test_roles(client, access, monkeypatch):
    assert client.get("/api/members").status_code == 401
    assert client.get("/api/members", headers=access()).status_code == 403
    admin = access("Admin")
    people = client.get("/api/members", headers=admin).json()
    assert {p["slug"] for p in people} == {"a"}
    assert (
        client.patch(
            "/api/members/" + people[0]["id"], headers=access("Admin", "b"), json={"role": "Viewer"}
        ).status_code
        == 404
    )
    monkeypatch.setattr(auth, "DEMO", False)
    assert client.get("/api/accounts").json() == []
    assert client.get("/api/members", headers=admin).status_code == 401
    assert client.post("/api/demo-login", json={"id": people[0]["id"]}).status_code == 403
