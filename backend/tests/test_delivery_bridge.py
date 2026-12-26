from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app import delivery_bridge as b
from app import delivery_worker as worker
from app import nova
from app.db import Base, Member, Org
from app.rc import providers
from app.requests import modes


@pytest.fixture
def active(monkeypatch):
    env = {
        "APP_ENV": "private_demo",
        "SPECFLOW_LAMBDA": "1",
        "AWS_REGION": "ap-northeast-1",
        "LIVE_ORG": b.SLUG,
        "JIRA_AUTH_MODE": "oauth",
        "JIRA_MODE": "live",
        "JIRA_PROJECT_KEY": "LAB",
        "JIRA_BASE_URL": "https://test.atlassian.net",
        "CONFLUENCE_MEMBER_ID": str(uuid4()),
        "DELIVERY_BRIDGE_ARN": "arn:aws:lambda:ap-northeast-1:000000000000:function:specflow-showcase-delivery",
        "OWNER_SECRET_ARN": "ref",
        "SITE_ENABLED": "true",
        "OWNER_BEDROCK_ENABLED": "true",
        "BEDROCK_MODEL_ID": nova.MODEL,
        "ANALYSIS_QUEUE_URL": "queue",
        "GITHUB_READ_ENABLED": "true",
    }
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    return env["CONFLUENCE_MEMBER_ID"]


def test_separate_workspace(active, monkeypatch):
    db = create_engine("sqlite://")
    Base.metadata.create_all(db)
    with Session(db) as s:
        b.provision(s)
        b.provision(s)
        member = s.get(Member, active)
        assert modes(s, member) == {"ai": "Bedrock", "jira": "Live", "project_key": "LAB"}
        assert providers.allowed("GITHUB", b.SLUG)
        assert not providers.allowed("GITHUB", "workday")
        org = Org(slug="workday", name="isolated")
        s.add(org)
        s.flush()
        other = SimpleNamespace(demo=True, id="other", role="Admin", organization_id=org.id)
        assert modes(s, other) == {"ai": "Bedrock", "jira": "Mock", "project_key": "DEMO"}
        monkeypatch.setenv("CONFLUENCE_MEMBER_ID", str(uuid4()))
        with pytest.raises(ValueError):
            b.provision(s)
        assert not b.owner(b.SLUG, member)


def test_no_owner_cookie(client, active):
    assert client.post("/api/delivery-login").status_code == 403
    assert client.post("/api/demo-login", json={"id": active}).status_code == 401


@pytest.mark.parametrize(
    "key",
    ["APP_ENV", "AWS_REGION", "SPECFLOW_LAMBDA", "LIVE_ORG", "DELIVERY_BRIDGE_ARN", "JIRA_AUTH_MODE"],
)
def test_gate(active, monkeypatch, key):
    monkeypatch.delenv(key)
    assert not b.enabled()
    assert not providers.allowed("GITHUB", b.SLUG)


def test_read_boundaries():
    spec = {"id": "site", "page": "17"}
    url = "https://api.atlassian.com/ex/confluence/site/wiki/api/v2/pages/17?body-format=storage"
    for path, method in [(url + "2", "GET"), (url.replace("17", "18"), "GET"), (url, "POST")]:
        with pytest.raises(ValueError):
            worker.request_for("confluence", spec, {"method": method, "url": path, "body": ""})
    assert (
        str(worker.request_for("confluence", spec, {"method": "GET", "url": url, "body": ""}).url) == url
    )
    base = "https://test-dev-ed.develop.my.salesforce.com"
    req = worker.request_for(
        "salesforce",
        {"base": base, "case": "00000001"},
        {"method": "GET", "url": base + "/services/data/v61.0/query?q=other", "body": ""},
    )
    assert "other" not in req.url.params["q"] and "00000001" in req.url.params["q"]
    with pytest.raises(ValueError):
        worker.request_for(
            "jira",
            {"key": "LAB", "url": base},
            {"method": "GET", "url": base + "/rest/api/3/issue/OTHER-1", "body": ""},
        )


def test_no_replay(monkeypatch):
    called = []

    def fail(name, item):
        called.append(name)
        raise httpx.RequestError("timeout")

    monkeypatch.setattr(b, "invoke", fail)
    with b.session("jira", "https://test.invalid/") as c, pytest.raises(httpx.RequestError):
        c.post("issue", json={})
    assert called == ["jira"]


def test_private_workday_is_isolated(active, monkeypatch):
    from sqlalchemy import select

    from app.rc import briefing, workday

    with Session(create_engine("sqlite://")) as s:
        Base.metadata.create_all(s.get_bind())
        with pytest.raises(RuntimeError):
            workday.create_samples(s)
        org = workday.create_samples(s, private_site=True)
        assert org.slug == "workday" and workday.create_samples(s, private_site=True).id == org.id
        actor = s.scalar(select(Member).filter_by(organization_id=org.id).order_by(Member.created_at))
        assert modes(s, actor)["jira"] == "Mock"
        assert not providers.allowed("GITHUB", org.slug)
        result = briefing.summarize(s, actor)
        assert len(result["projects"]) == len(result["items"]) == 5
        assert all(
            any(row[k] for row in result["items"]) for k in ("late", "confirm", "progress", "accept")
        )
        monkeypatch.setenv("APP_ENV", "production")
        with pytest.raises(RuntimeError):
            workday.create_samples(s, private_site=True)


def test_workday_activities(active):
    from sqlalchemy import select

    from app.rc import briefing, workday
    from app.rc.models import Case, Decision, Defect, Execution, Link, Report, Source

    db = create_engine("sqlite://")
    Base.metadata.create_all(db)
    with Session(db, expire_on_commit=False) as s:
        org = workday.create_samples(s, private_site=True)
        assert workday.activities(s)["added"]
        assert not workday.activities(s)["added"]
        actor = s.scalar(select(Member).filter_by(organization_id=org.id).order_by(Member.created_at))
        data = briefing.summarize(s, actor)
        assert any(x["accept"] for x in data["items"])
        assert data["decisions"] and any(g["owner"] == "Eric Huang" for g in data["overlaps"])
        for table in [Defect, Report, Source, Case, Execution, Link]:
            assert s.scalar(select(table).where(table.organization_id == org.id))
        assert not s.scalar(select(Decision))
