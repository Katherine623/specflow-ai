import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app import auth
from app.db import Base, Member, Org, Requirement, Session, create_db_engine
from app.rc import briefing, meetings, workday


def test_private_meeting_scope_and_deliberate_sharing():
    engine = create_db_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(bind=engine) as s:
        auth.bootstrap(s)
        sample = workday.create_samples(s)
        people = s.scalars(
            select(Member).filter_by(organization_id=sample.id, role="PM").order_by(Member.created_at)
        ).all()
        actor, peer = people[:2]
        outsider = s.scalar(select(Member).join(Org).where(Org.slug == "b"))
        project = "Enterprise SSO Integration"
        case = meetings.Meeting(
            mode="Manual",
            project=project,
            title="停權範圍",
            notes="決議：協作者分批上線。\n待辦：確認外部名冊，負責人：Eric，期限：2027-01-02",
        )
        did = meetings.create(case, s, actor)["id"]
        assert any(x["id"] == did for x in meetings.meetings(s, actor, project))
        assert not any(x["id"] == did for x in meetings.meetings(s, actor, "Customer Portal Upgrade"))
        assert not any(x["id"] == did for x in meetings.meetings(s, peer, project))
        assert not any(
            "協作者分批上線" in str(p.get("decision")) for p in briefing.summarize(s, peer)["projects"]
        )
        assert any(
            "協作者分批上線" in str(p.get("decision")) for p in briefing.summarize(s, actor)["projects"]
        )
        with pytest.raises(HTTPException) as error:
            meetings.create(case, s, outsider)
        assert error.value.status_code == 404
        with pytest.raises(HTTPException) as error:
            meetings.draft(did, s, actor, False)
        assert error.value.status_code == 422
        with pytest.raises(HTTPException) as error:
            meetings.draft(did, s, peer, True)
        assert error.value.status_code == 404
        rid = meetings.draft(did, s, actor, True)["id"]
        assert meetings.draft(did, s, actor, True)["id"] == rid
        req = s.get(Requirement, rid)
        assert req.project_id == next(
            x["project_id"] for x in briefing.summarize(s, actor)["projects"] if x["name"] == project
        )
