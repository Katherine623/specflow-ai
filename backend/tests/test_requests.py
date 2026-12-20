import pytest
from sqlalchemy import func, select

from app.db import Org, Requirement, Session

data = {
    "title": "部門報表",
    "source": "Email",
    "customer": "橙星",
    "project": "營運",
    "original": "希望主管下載自己部門的報表",
}


@pytest.fixture
def req(client, pm):
    res = client.post("/api/requirements", headers=pm, json=data)
    assert res.status_code == 201
    return res.json()


def test_create_and_scope(req, pm, client, access):
    path = "/api/requirements/" + req["id"]
    assert req["status"] == "Draft"
    assert client.get(path, headers=access(org="b")).status_code == 404
    assert client.put(path, headers=access("Viewer"), json=dict(data, revision=1)).status_code == 403
    assert (
        client.post(
            path + "/feedback", headers=access("Engineer"), json={"content": "確認下載格式"}
        ).status_code
        == 200
    )
    assert client.get(path, headers=pm).json()["feedback"]
    assert client.post("/api/requirements", headers=pm, json=dict(data, original=" ")).status_code == 422
    assert (
        client.get("/api/requirements?q=部門&status=Draft&size=1", headers=pm).json()["items"][0][
            "title"
        ]
        == data["title"]
    )
    dash = client.get("/api/dashboard", headers=pm).json()
    with Session() as s:
        assert dash["total"] == s.scalar(
            select(func.count()).select_from(Requirement).join(Org).where(Org.slug == "a")
        )
    assert len(dash["incoming"]) == 30
