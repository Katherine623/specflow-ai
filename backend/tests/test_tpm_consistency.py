from sqlalchemy import select

from app import auth
from app.db import Base, Member, Org, Session, create_db_engine
from app.rc import briefing, work, workday
from app.rc.copilot import Ask, dispatch


def test_assistant_matches_workday_and_tasks():
    engine = create_db_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(bind=engine) as s:
        auth.bootstrap(s)
        sample = workday.create_samples(s)
        actor = s.scalar(select(Member).filter_by(organization_id=sample.id, role="PM"))
        outsider = s.scalar(select(Member).join(Org).where(Org.slug == "a"))
        board = work.tasks(s, actor)
        feed = briefing.summarize(s, actor)

        def ask(question, **scope):
            return dispatch(s, actor, Ask(question=question, **scope))

        # 逾期數與工作總覽「已逾期」一致；本人的逾期任務另以任務計數。
        assert ask("What is overdue today?")["total"] == sum(x["late"] for x in feed["items"])
        assert ask("我的逾期任務")["total"] == sum(
            bool(x["overdue"]) and x["assignee_id"] == actor.id and x["status"] != "done"
            for x in board["tasks"]
        )
        mine = [
            item
            for item in feed["items"]
            if item["mine"]
            and item["action"] != "complete"
            and (
                item["late"]
                or item["today"]
                or item["blocked"]
                or item["risk"] == "High"
                or item["confirm"]
                or item["accept"]
                or (item["action"] == "task" and not item["due"])
            )
        ]
        for question in ("今天我該先處理什麼？", "我的今日待辦", "What should I work on today?"):
            answer = ask(question)
            assert answer["total"] == len(mine)
            assert [row["url"] for row in answer["sources"]] == [row["url"] for row in mine[:12]]
        assert ask("今天到期")["total"] == sum(
            x["due"] == board["today"] and x["status"] != "done" for x in board["tasks"]
        )
        assert ask("我今天有哪些到期任務？")["total"] == sum(
            x["due"] == board["today"] and x["assignee_id"] == actor.id and x["status"] != "done"
            for x in board["tasks"]
        )
        waiting = {x["id"] for x in board["tasks"] if x["waiting_for"] or x["status"] == "blocked"}
        assert {x["url"].split("=")[-1] for x in ask("哪些任務被卡住？")["sources"]} == waiting
        expected = {"/uat?rid=" + x["id"] for x in feed["items"] if x["accept"]}
        assert {x["url"] for x in ask("Which requests are awaiting acceptance?")["sources"]} == expected
        assert ask("哪些待驗收", project="Customer Portal Upgrade")["total"] == 1
        assert ask("哪些待驗收", project="Enterprise SSO Integration")["total"] == 0
        assert ask("Jira Done 還沒驗收")["total"] == 0
        assert ask("哪些需求變更")["total"] == 5
        waiting_request = next(x for x in feed["items"] if x["accept"])
        report = briefing.weekly(s, actor)
        for lang in ("zh", "en"):
            assert any(
                waiting_request["title"] in line
                and waiting_request["project"] in line
                and waiting_request["request_owner"] in line
                for line in report[lang].splitlines()
            )
            assert (
                waiting_request["title"]
                not in briefing.weekly(s, actor, "Enterprise SSO Integration")[lang]
            )
        assert not ask("逾期", project="Unknown")["sources"]
        for q in ("哪些待驗收", "哪些任務被卡住", "哪些需求變更", "今天要做什麼", "逾期"):
            assert not dispatch(s, outsider, Ask(question=q))["sources"]
