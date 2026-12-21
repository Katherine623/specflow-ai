from datetime import timedelta

import pytest
from sqlalchemy import func, select

from app import auth
from app.db import Base, Member, Org, Requirement, Session, create_db_engine
from app.jira_read import today
from app.rc import briefing, work, workday
from app.rc.models import AcceptanceMark, ChangeChoice, Document, Raid, Task


def test_workday_examples_are_isolated_and_linked(monkeypatch):
    engine = create_db_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(bind=engine) as s:
        auth.bootstrap(s)
        sample = workday.create_samples(s)
        assert workday.create_samples(s).id == sample.id
        members = s.scalars(
            select(Member).filter_by(organization_id=sample.id).order_by(Member.created_at)
        ).all()
        actor = members[0]
        assert actor.demo and actor.role == "PM"
        external = s.scalar(select(Member).join(Org).where(Org.slug == "a"))
        assert not briefing.summarize(s, external)["items"]
        data = briefing.summarize(s, actor)
        assert len(data["items"]) == 5
        assert [sum(x[k] for x in data["items"]) for k in ("late", "confirm", "progress", "accept")] == [
            1,
            2,
            2,
            1,
        ]
        assert all(
            p["owners"]
            and p["start"] < today() < p["due"]
            and p["change"]
            and p["decision"]
            and p["customers"]
            for p in data["projects"]
        )
        assert {p["name"] for p in data["projects"]} == {
            "Enterprise SSO Integration",
            "Salesforce CRM Integration",
            "Customer Portal Upgrade",
            "Regional Reporting Platform",
            "Multilingual System Rollout",
        }
        assert all(not p["decision"] for p in briefing.summarize(s, members[1])["projects"])
        assert sum(1 for w in work.tasks(s, actor)["tasks"] if w["requires"]) >= 5
        assert all(x["uat"] != "Passed" for x in data["items"])
        for table, count in [
            (Requirement, 5),
            (Document, 5),
            (ChangeChoice, 5),
            (Task, 20),
            (AcceptanceMark, 5),
            (Raid, 5),
        ]:
            assert (
                s.scalar(
                    select(func.count()).select_from(table).where(table.organization_id == sample.id)
                )
                == count
            )
        first = s.scalar(select(Task).filter_by(organization_id=sample.id))
        first.title = "已手動調整的工作"
        s.commit()
        workday.create_samples(s)
        assert first.title == "已手動調整的工作"
        monkeypatch.setenv("APP_ENV", "production")
        with pytest.raises(RuntimeError):
            workday.create_samples(s)
    engine.dispose()


def test_relative_dates_do_not_depend_on_build_date(monkeypatch):
    engine = create_db_engine("sqlite://")
    Base.metadata.create_all(engine)
    anchor = today() + timedelta(days=400)
    monkeypatch.setattr(workday, "today", lambda: anchor)
    monkeypatch.setattr(briefing, "today", lambda: anchor)
    with Session(bind=engine) as s:
        org = workday.create_samples(s)
        actor = s.scalar(select(Member).filter_by(organization_id=org.id))
        data = briefing.summarize(s, actor)
        assert sum(x["late"] for x in data["items"]) == 1
        assert sum(x["today"] for x in data["items"]) == 1
        assert all(p["due"] > anchor for p in data["projects"])
    engine.dispose()
