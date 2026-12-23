"""總覽、風險、報表與助手對同一需求的交付狀態必須一致，包含未啟用 Jira 的工作區。"""

from datetime import date, timedelta

from test_requests import data
from test_work import workspace


def request(client, h, delivery, title):
    body = {**data, "title": title, "project": title, "delivery": delivery.isoformat()}
    r = client.post("/api/requirements", headers=h, json=body).json()
    for _ in range(3):
        if r["status"] == "Pending Review":
            break
        answers = {
            q["id"]: "部門主管，只能下載所屬部門" for q in (r["result"] or {}).get("questions", [])
        }
        r = client.post(
            "/api/requirements/" + r["id"] + "/analyze",
            headers=h,
            json={"revision": r["revision"], "answers": answers},
        ).json()
    assert r["status"] == "Pending Review"
    approved = client.post(
        "/api/requirements/" + r["id"] + "/decision?approve=true",
        headers=h,
        json={"revision": r["revision"]},
    )
    assert approved.json()["status"] == "Approved"
    return r["id"]


def accept(client, h, rid):
    vid = client.get("/api/trace?rid=" + rid, headers=h).json()["rows"][0]["vid"]
    target = {"requirement_id": rid, "version_id": vid}

    def post(path, **kw):
        response = client.post("/api/quality/" + path, headers=h, json={**target, **kw})
        assert response.status_code == 200, response.text
        return response.json()

    cases = post("plans")["created"]
    post("confirm", ids=cases, confirm=True)
    for case in cases:
        post("run", case_id=case, status="Passed", actual="符合", evidence="QA-1", environment="QA")
    sign = {"status": "Passed", "confirm": True, "comment": "業務確認", "evidence": "簽核紀錄"}
    post("sign", phase="SIT", **sign)
    post("sign", phase="UAT", **sign)


def answers(client, h, rid):
    """回傳各端點對同一需求的判斷，供逐項比對。"""
    item = next(x for x in client.get("/api/briefing", headers=h).json()["items"] if x["id"] == rid)
    automatic = {
        x["title"]
        for x in client.get("/api/risks", headers=h).json()["items"]
        if x["requirement_id"] == rid and x["automatic"]
    }
    report = client.get("/api/reports", headers=h).json()
    row = next(x for x in report["items"] if x["id"] == rid)
    assistant = client.post("/api/copilot", headers=h, json={"question": "有哪些未結風險？"}).json()
    assert assistant["tool"] == "get_open_risks"
    return {
        "briefing": item,
        "risks": automatic,
        "report": report,
        "row": row,
        "assistant": any(rid in x["url"] for x in assistant["sources"]),
    }


def today(client, h):
    return date.fromisoformat(client.get("/api/tasks", headers=h).json()["today"])


def test_accepted_request_is_not_overdue_without_jira(client):
    h, _ = workspace(client)
    rid = request(client, h, today(client, h) - timedelta(days=3), "報表權限上線")
    accept(client, h, rid)
    x = answers(client, h, rid)
    assert not x["briefing"]["late"] and x["briefing"]["action"] == "complete"
    assert x["briefing"]["uat"] == "Passed" and x["briefing"]["risk"] == "Low"
    assert not x["risks"] & {"overdue", "delayed_uat", "blocked"}
    assert not x["row"]["late"] and x["row"]["accepted"]
    assert x["report"]["indicators"]["health"] == "Stable"
    assert "逾期" not in x["report"]["summary"] and "高風險" not in x["report"]["summary"]
    assert not x["assistant"]
    # 未啟用 Jira 時不要求工單證據，Jira 完成也從未代替驗收。
    rows = client.get("/api/trace?rid=" + rid, headers=h).json()["rows"]
    assert all("unlinked_jira" not in r["gaps"] for r in rows)
    project = next(p for p in client.get("/api/briefing", headers=h).json()["projects"])
    assert all(c["reason"] != "unlinked_jira" for c in project["readiness"]["checks"])


def test_unaccepted_overdue_request_is_late_everywhere(client):
    h, _ = workspace(client)
    rid = request(client, h, today(client, h) - timedelta(days=3), "跨部門報表下載")
    x = answers(client, h, rid)
    assert x["briefing"]["late"] and x["briefing"]["risk"] == "High"
    assert "overdue" in x["risks"]
    assert x["row"]["late"] and not x["row"]["accepted"]
    assert x["report"]["indicators"]["health"] == "Critical"
    assert "逾期 1 筆" in x["report"]["summary"]
    assert x["assistant"]

    # 後端組成的中文說明使用中文狀態名稱，英文維持原值。
    def evidence(en):
        items = client.get(f"/api/risks?en={en}", headers=h).json()["items"]
        return next(r["evidence"] for r in items if r["requirement_id"] == rid and r["automatic"])

    assert "已核准" in evidence("false") and "Approved" not in evidence("false")
    assert "Approved" in evidence("true")
    answer = client.post("/api/copilot", headers=h, json={"question": "專案狀態"}).json()
    assert answer["tool"] == "get_project_status"
    assert next(x["detail"] for x in answer["sources"] if rid in x["url"]) == "已核准 · 待驗收"


def test_finished_work_waits_for_acceptance_without_jira(client):
    h, _ = workspace(client)
    day = today(client, h)
    rid = request(client, h, day - timedelta(days=3), "月報下載驗收")
    owner = client.get("/api/me", headers=h).json()["id"]
    task = {"title": "完成下載功能", "assignee_id": owner, "requirement_id": rid}
    tid = client.post("/api/tasks", headers=h, json=task).json()["id"]
    done = client.patch("/api/tasks/" + tid, headers=h, json={"revision": 1, "status": "done"})
    assert done.status_code == 200
    x = answers(client, h, rid)
    assert not x["briefing"]["late"] and x["briefing"]["accept"]
    assert x["briefing"]["action"] == "accept"
    assert "delayed_uat" in x["risks"] and "overdue" not in x["risks"]
    assert not x["row"]["late"] and not x["row"]["accepted"]
    assert "逾期" not in x["report"]["summary"]
    assert x["assistant"]


def test_jira_done_waits_for_acceptance_and_jira_delay_is_late(client):
    from test_hub import team

    (h,) = team("PM")
    rows = {}
    for scenario in ("done", "delayed"):
        rid = request(client, h, today(client, h) + timedelta(days=10), "Jira 交付 " + scenario)
        doc = client.get("/api/requirements/" + rid, headers=h).json()
        doc = client.post(
            f"/api/requirements/{rid}/jira",
            headers=h,
            json={"revision": doc["revision"], "confirm": True},
        ).json()
        assert doc["status"] == "Jira Created"
        synced = client.post(
            f"/api/requirements/{rid}/sync",
            headers=h,
            json={"issue_id": doc["issue"]["id"], "scenario": scenario},
        )
        assert synced.status_code == 200
        rows[scenario] = answers(client, h, rid)
    done, late = rows["done"], rows["delayed"]
    # Jira 完成只代表開發完成，仍待業務驗收，不算逾期也不算已交付。
    assert done["briefing"]["accept"] and not done["briefing"]["late"]
    assert "delayed_uat" in done["risks"] and "overdue" not in done["risks"]
    assert not done["row"]["late"] and not done["row"]["accepted"] and done["assistant"]
    assert late["briefing"]["late"] and "overdue" in late["risks"]
    assert late["row"]["late"] and late["assistant"]


def test_assistant_overdue_matches_home_count(client):
    from test_hub import team

    (h,) = team("PM")
    day = today(client, h)
    jira = request(client, h, day + timedelta(days=10), "交期延誤需求")
    doc = client.get("/api/requirements/" + jira, headers=h).json()
    doc = client.post(
        f"/api/requirements/{jira}/jira", headers=h, json={"revision": doc["revision"], "confirm": True}
    ).json()
    client.post(
        f"/api/requirements/{jira}/sync",
        headers=h,
        json={"issue_id": doc["issue"]["id"], "scenario": "delayed"},
    )
    work = request(client, h, day + timedelta(days=10), "任務逾期需求")
    owner = client.get("/api/me", headers=h).json()["id"]
    task = {"title": "驗證離職帳號停權", "assignee_id": owner, "requirement_id": work}
    tid = client.post(
        "/api/tasks", headers=h, json={**task, "due": (day - timedelta(days=1)).isoformat()}
    ).json()["id"]
    items = client.get("/api/briefing", headers=h).json()["items"]
    assert {x["id"] for x in items if x["late"]} == {jira, work}

    def ask(question, **extra):
        return client.post("/api/copilot", headers=h, json={"question": question, **extra}).json()

    answer = ask("有哪些逾期的需求？")
    assert answer["tool"] == "get_overdue_tasks"
    assert answer["total"] == sum(x["late"] for x in items) == 2
    assert answer["conclusion"] == "逾期 · 2 筆需求（另有 1 項任務逾期）"
    assert {x["url"] for x in answer["sources"]} == {
        f"/requirements/{jira}?tab=delivery",
        f"/requirements/{work}",
        f"/tasks?task={tid}",
    }
    assert ask("What is overdue?", en=True)["conclusion"] == "Overdue · 2 requests (plus 1 overdue task)"
    mine = ask("我的逾期任務")
    assert mine["conclusion"] == "我負責 · 逾期任務 · 1" and mine["total"] == 1
