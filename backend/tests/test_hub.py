"""整合中心：狀態、同步動態、權限與租戶隔離，回應不得出現內部用語。"""

import json
import re
from uuid import uuid4

from test_work import workspace

from app.auth import start_session
from app.db import Member, Org, Session, User

SYSTEMS = ["salesforce", "confluence", "jira", "github"]
BANNED = re.compile(
    r"模擬|虛構|練習|示範|範例|mock|demo|sample|simulat|fake|practice|fictional|dummy", re.IGNORECASE
)
SYSTEM_KEYS = {"key", "name", "status", "last_sync", "summary", "summary_en"}
# 中文欄位不應直接顯示英文狀態、流程或工作名稱。
RAW = re.compile(
    r"To Do|In Progress|\bDone\b|Blocked|On Hold|Ready for QA|Testing|Reopened|Managed project CI"
    r"|\b(?:build|test)\b"
)
EVENT_KEYS = {"id", "system", "title", "title_en", "detail", "detail_en", "at", "action"}


def team(*roles):
    """建立獨立的內建連線工作區，避免與其他測試共用資料。"""
    with Session() as s:
        org = Org(name="Northwind " + uuid4().hex[:6], slug="hub-" + uuid4().hex)
        s.add(org)
        s.flush()
        headers = []
        for role in roles:
            user = User(name=role, email=uuid4().hex + "@northwind.test")
            s.add(user)
            s.flush()
            member = Member(organization_id=org.id, user_id=user.id, role=role, demo=True)
            s.add(member)
            s.flush()
            headers.append({"Authorization": "Bearer " + start_session(s, member, "sign-in")["token"]})
    return headers


def clean(payload):
    text = json.dumps(payload, ensure_ascii=False)
    assert not BANNED.search(text), BANNED.search(text)[0]
    return payload


def test_story_events_and_order(client):
    (pm,) = team("PM")
    seen = []

    def sync(system, status=200):
        response = client.post(f"/api/hub/{system}/sync", headers=pm)
        assert response.status_code == status, response.text
        if status == 200:
            event = clean(response.json())["event"]
            assert set(event) == EVENT_KEYS and event["system"] == system
            seen.append(event)
            return event
        return response.json()["detail"]

    hub = clean(client.get("/api/hub", headers=pm).json())
    assert [x["key"] for x in hub["systems"]] == SYSTEMS
    assert all(set(x) == SYSTEM_KEYS and x["status"] == "active" for x in hub["systems"])
    assert all(x["last_sync"] for x in hub["systems"])
    # 第一次開啟時四個系統各自動同步一次，外部動態不是空白。
    assert sorted(x["system"] for x in hub["events"]) == sorted(SYSTEMS)
    first = {x["system"]: x for x in hub["events"]}
    assert client.get("/api/hub", headers=pm).json()["events"] == hub["events"]

    case = first["salesforce"]
    assert case["title"] == "新客訴案件：代理主管下載報表（澄光零售）"
    assert case["action"]["kind"] == "post" and case["action"]["label_en"] == "Create requirement"
    assert sync("salesforce")["title"].startswith("客訴案件更新")
    assert sync("salesforce", 409) == "Nothing new to sync"
    created = client.post(case["action"]["path"], headers=pm).json()
    assert client.get("/api/requirements/" + created["id"], headers=pm).status_code == 200

    page = first["confluence"]
    assert "第 1 版" in page["title"] and "3 days" in page["detail_en"]
    change = sync("confluence")
    assert "第 2 版" in change["title"] and "三天改為七天" in change["detail"]
    assert change["action"]["href"] == "/requirements/" + created["id"]
    assert sync("confluence", 409) == "Nothing new to sync"

    delayed = first["jira"]
    assert "交期延誤" in delayed["title"]
    assert delayed["detail"].startswith("進行中 · 已逾期") and delayed["detail_en"].startswith(
        "In Progress"
    )
    titles = [sync("jira")["title"] for _ in range(5)]
    for title, word in zip(titles, ["受阻", "待測試", "已完成", "重新開啟", "交期延誤"]):
        assert word in title
    done = seen[-3]
    assert "UAT" in done["detail_en"] and done["action"]["href"].endswith("?tab=delivery")
    jira = seen[-5:]
    assert jira[0]["detail"].startswith("進行中 → 受阻") and jira[0]["detail_en"].startswith(
        "In Progress →"
    )
    assert jira[2]["detail"].startswith("測試中 → 已完成")
    assert not any(RAW.search(x["title"] + x["detail"]) for x in [delayed, *jira])

    failed = first["github"]
    assert failed["title"].startswith("CI 失敗") and "view=readiness" in failed["action"]["href"]
    assert "測試未通過" in failed["detail"] and not RAW.search(failed["detail"])
    assert "test failed" in failed["detail_en"]
    assert sync("github")["title"].startswith("CI 通過")
    assert sync("github", 409) == "Nothing new to sync"

    hub = clean(client.get("/api/hub", headers=pm).json())
    events = hub["events"]
    assert 0 < len(events) <= 30
    assert [x["at"] for x in events] == sorted((x["at"] for x in events), reverse=True)
    assert {x["id"] for x in seen} <= {x["id"] for x in events}
    systems = {x["key"]: x for x in hub["systems"]}
    assert systems["salesforce"]["summary"] == "1 筆客訴案件 · 1 筆已轉成需求"
    assert systems["confluence"]["summary_en"] == "1 page · latest version 2"
    assert all(systems[x]["last_sync"] for x in SYSTEMS)


def test_first_visit_syncs_once_as_the_workspace_pm(client):
    viewer, pm = team("Viewer", "PM")
    hub = clean(client.get("/api/hub", headers=viewer).json())
    assert sorted(x["system"] for x in hub["events"]) == sorted(SYSTEMS)
    # 查看者先開啟時，自動同步建立的需求仍由 PM 負責；之後開啟不會再同步。
    href = next(x for x in hub["events"] if x["system"] == "jira")["action"]["href"]
    rid = href.split("/")[2].split("?")[0]
    assert client.get("/api/requirements/" + rid, headers=pm).json()["owner"] == "PM"
    assert client.get("/api/hub", headers=pm).json()["events"] == hub["events"]


def test_roles_tenants_and_unknown_systems(client):
    pm, viewer, engineer = team("PM", "Viewer", "Engineer")
    (outsider,) = team("PM")
    assert client.post("/api/hub/salesforce/sync", headers=viewer).status_code == 403
    assert client.post("/api/hub/jira/sync", headers=engineer).status_code == 403
    assert client.post("/api/hub/erp/sync", headers=pm).status_code == 404
    assert client.get("/api/hub").status_code == 401
    mine = client.post("/api/hub/jira/sync", headers=pm).json()["event"]
    case = client.post("/api/hub/salesforce/sync", headers=pm).json()["event"]
    assert mine["id"] in {x["id"] for x in client.get("/api/hub", headers=viewer).json()["events"]}
    other = clean(client.get("/api/hub", headers=outsider).json())
    assert {mine["id"], case["id"]}.isdisjoint({x["id"] for x in other["events"]})
    assert client.post(case["action"]["path"], headers=outsider).status_code == 404


def test_not_configured_workspace(client):
    h, _ = workspace(client)
    hub = clean(client.get("/api/hub", headers=h).json())
    assert [x["status"] for x in hub["systems"]] == ["not_configured"] * 4
    assert not hub["events"]
    response = client.post("/api/hub/salesforce/sync", headers=h)
    assert response.status_code == 409 and response.json()["detail"] == "Integration not connected"
    (admin,) = team("Admin")
    org = client.get("/api/me", headers=admin).json()
    switch = {"name": org["org"], "jira_enabled": False}
    assert client.patch("/api/organization", headers=admin, json=switch).status_code == 200
    hub = clean(client.get("/api/hub", headers=admin).json())
    assert [x["status"] for x in hub["systems"]] == ["active", "active", "not_configured", "active"]
    blocked = client.post("/api/hub/jira/sync", headers=admin)
    assert blocked.status_code == 409
    assert blocked.json()["detail"] == "Turn on Jira in workspace settings first"


def test_reset_restarts_story_and_keeps_user_data(client):
    admin, pm, viewer = team("Admin", "PM", "Viewer")
    (other,) = team("PM")

    def sync(h, system):
        response = client.post(f"/api/hub/{system}/sync", headers=h)
        assert response.status_code == 200, response.text
        return response.json()["event"]

    def story(h):
        return [sync(h, system) for system in SYSTEMS]

    first = story(pm)
    created = client.post(first[0]["action"]["path"], headers=pm).json()["id"]
    for system in SYSTEMS:
        sync(pm, system)
    story(other)
    untouched = client.get("/api/hub", headers=other).json()

    assert client.post("/api/hub/reset", headers=pm).status_code == 403
    assert client.post("/api/hub/reset", headers=viewer).status_code == 403
    result = client.post("/api/hub/reset", headers=admin)
    assert result.status_code == 200
    assert clean(result.json()) == {
        "reset": True,
        "removed": {"salesforce": 1, "confluence": 2, "jira": 2, "github": 1},
    }
    assert "integration-reset" in client.get("/api/audit", headers=admin).text

    hub = clean(client.get("/api/hub", headers=pm).json())
    # 重設後再開啟會重新自動同步一次：故事從第一步開始，動態不是空白。
    again = {x["system"]: x for x in hub["events"]}
    assert len(hub["events"]) == 4 and sorted(again) == sorted(SYSTEMS)
    assert [again[x]["title"] for x in SYSTEMS] == [x["title"] for x in first]
    assert {x["id"] for x in again.values()}.isdisjoint({x["id"] for x in first})
    summary = {x["key"]: x["summary"] for x in hub["systems"]}
    assert summary["salesforce"] == "1 筆客訴案件 · 0 筆已轉成需求"
    assert summary["confluence"] == "1 份規格頁 · 最新第 1 版"
    assert summary["github"] == "1 個儲存庫 · CI 失敗 1"
    # 整合中心建立的需求與工單保留，工單從故事開始前的狀態重新推進。
    assert summary["jira"] == "1 張工單 · 逾期 1 · 開發完成 0"
    assert client.get("/api/requirements/" + created, headers=pm).status_code == 200
    assert client.get("/api/hub", headers=other).json() == untouched


def test_reset_requires_connected_workspace(client):
    h, _ = workspace(client)
    response = client.post("/api/hub/reset", headers=h)
    assert response.status_code == 409 and response.json()["detail"] == "Integration not connected"


def test_reset_handles_records_without_snapshot(client):
    from sqlalchemy import select

    from app.db import Audit

    admin, pm = team("Admin", "PM")
    event = client.post("/api/hub/jira/sync", headers=pm).json()["event"]
    rid = event["action"]["href"].split("/")[2].split("?")[0]
    with Session() as s:
        entry = s.scalar(
            select(Audit).where(Audit.action == "integration-sync", Audit.requirement_id == rid)
        )
        entry.details = {k: v for k, v in entry.details.items() if k not in ("run", "before")}
        s.commit()
    assert client.post("/api/hub/reset", headers=admin).json()["removed"]["jira"] == 1
    current = client.get(f"/api/requirements/{rid}/delivery", headers=pm).json()["current"]
    assert current["jira_status"] == "Done"
    assert "交期延誤" in client.post("/api/hub/jira/sync", headers=pm).json()["event"]["title"]


def test_converted_case_joins_the_customer_project(client):
    (pm,) = team("PM")
    (fresh,) = team("PM")
    known = {
        "title": "門市報表權限",
        "customer": "澄光零售",
        "project": "營運報表交付",
        "original": "門市主管只能下載所屬門市的報表。",
        "source": "Email",
    }
    assert client.post("/api/requirements", headers=pm, json=known).status_code == 201

    def convert(h):
        event = client.post("/api/hub/salesforce/sync", headers=h).json()["event"]
        rid = client.post(event["action"]["path"], headers=h).json()["id"]
        return client.get("/api/requirements/" + rid, headers=h).json()["input"]

    joined = convert(pm)
    assert joined["customer"] == "澄光零售" and joined["project"] == "營運報表交付"
    assert convert(fresh)["project"] == "客戶案件"


def preview_admin():
    """本機單人預覽的工作區（代號 workspace），Jira 依預設停用。"""
    from sqlalchemy import select

    with Session() as s:
        org = s.scalar(select(Org).where(Org.slug == "workspace"))
        if not org:
            org = Org(name="Northstar Commerce", slug="workspace")
            s.add(org)
        org.jira_enabled = False
        s.flush()
        user = User(name="Program Owner", email=uuid4().hex + "@northstar.test")
        s.add(user)
        s.flush()
        member = Member(organization_id=org.id, user_id=user.id, role="Admin", demo=False)
        s.add(member)
        s.flush()
        token = start_session(s, member, "sign-in")["token"]
        return org.id, {"Authorization": "Bearer " + token}


def test_local_preview_uses_builtin_connectors(client, monkeypatch):
    from app.rc.workday import create_samples

    monkeypatch.setenv("LOCAL_SINGLE_USER", "true")
    monkeypatch.setenv("LOCAL_PREVIEW_DATA", "true")
    oid, admin = preview_admin()
    with Session() as s:
        create_samples(s, local=True, org=s.get(Org, oid))
    hub = clean(client.get("/api/hub", headers=admin).json())
    assert [x["status"] for x in hub["systems"]] == ["active", "active", "not_configured", "active"]
    # 預覽工作區的設定頁沒有工單追蹤開關，Jira 依工作區設定維持未連線。
    assert hub["systems"][2]["summary"] == "此工作區尚未連線 Jira"
    assert client.post("/api/hub/jira/sync", headers=admin).json()["detail"] == (
        "Integration not connected"
    )
    for system in ("salesforce", "confluence", "github"):
        response = client.post(f"/api/hub/{system}/sync", headers=admin)
        assert response.status_code == 200, response.text
        clean(response.json())
    assert client.post("/api/crm/sync", headers=admin).status_code == 200

    org = client.get("/api/me", headers=admin).json()["org"]
    switch = {"name": org, "jira_enabled": True}
    assert client.patch("/api/organization", headers=admin, json=switch).status_code == 200
    jira = client.post("/api/hub/jira/sync", headers=admin)
    assert jira.status_code == 200 and "交期延誤" in clean(jira.json())["event"]["title"]
    assert client.post("/api/hub/reset", headers=admin).status_code == 200

    # 其他租戶不受預覽設定影響。
    h, _ = workspace(client)
    assert {x["status"] for x in client.get("/api/hub", headers=h).json()["systems"]} == {
        "not_configured"
    }
    assert client.post("/api/crm/sync", headers=h).status_code == 403


def test_preview_connectors_stay_closed_in_production(client, monkeypatch):
    monkeypatch.setenv("LOCAL_SINGLE_USER", "true")
    monkeypatch.setenv("LOCAL_PREVIEW_DATA", "true")
    _, admin = preview_admin()
    monkeypatch.setenv("APP_ENV", "production")
    hub = clean(client.get("/api/hub", headers=admin).json())
    assert [x["status"] for x in hub["systems"]] == ["not_configured"] * 4
    response = client.post("/api/hub/salesforce/sync", headers=admin)
    assert response.status_code == 409 and response.json()["detail"] == "Integration not connected"
    assert client.post("/api/hub/reset", headers=admin).status_code == 409
    assert client.post("/api/crm/sync", headers=admin).status_code == 403
