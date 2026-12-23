"""助手依加總分數選擇工具，英文詞須為完整單字，中文沿用既有問法。"""

import pytest

from app.rc.copilot import TOOLS, VOCABULARY, WORKDAY_QUERIES, choose

CASES = [
    # 英文：子字串不得誤判（latest ≠ test、capital ≠ api、evaluate ≠ uat）
    ("Show the latest commits", "get_github_activity"),
    ("Show GitHub activity for the latest release", "get_github_activity"),
    ("capital project status", "get_project_status"),
    ("Any news on the capital project?", "get_project_status"),
    ("update on rapid deployment", "get_project_status"),
    ("evaluate today risks", "get_open_risks"),
    ("How should I evaluate today risks?", "get_open_risks"),
    ("What risks need attention today?", "get_open_risks"),
    ("What dependencies remain?", "get_open_risks"),
    ("What is overdue today?", "get_overdue_tasks"),
    ("Which tasks are delayed?", "get_overdue_tasks"),
    ("Which projects might slip?", "get_delay_impact"),
    ("What is the delay impact on the portal?", "get_delay_impact"),
    ("Which APIs are affected?", "get_change_impact"),
    ("Which requirements changed?", "get_change_impact"),
    ("Which Jira issues still need UAT?", "get_uat_status"),
    ("Which requests are awaiting acceptance?", "get_uat_status"),
    ("Which requests lack tests?", "get_test_coverage"),
    ("What is our test coverage?", "get_test_coverage"),
    ("Weekly project status", "generate_weekly_report"),
    ("Which pull requests are open?", "get_github_activity"),
    ("Show Jira progress", "get_jira_progress"),
    ("Search the knowledge base for the export spec", "search_knowledge_base"),
    ("Show REQ-0012", "get_requirement_details"),
    ("Pending decisions", "get_decisions"),
    ("Which tasks are blocked?", "get_waiting_tasks"),
    ("What is due today?", "get_due_today"),
    ("What should I work on today?", "get_today_focus"),
    ("What are my open tasks?", "get_assigned_tasks"),
    # 中文：既有問法維持原工具
    ("今天我最應該處理什麼", "get_open_risks"),
    ("今天最該處理哪些風險？", "get_open_risks"),
    ("有哪些未結風險？", "get_open_risks"),
    ("哪些跨部門依賴未解除？", "get_open_risks"),
    ("今天我該先處理什麼？", "get_today_focus"),
    ("我的今日待辦", "get_today_focus"),
    ("今天要處理什麼？", "get_today_focus"),
    ("今天該先做什麼？", "get_today_focus"),
    ("今天到期", "get_due_today"),
    ("我今天有哪些到期任務？", "get_due_today"),
    ("哪些任務被卡住？", "get_waiting_tasks"),
    ("哪些待驗收", "get_uat_status"),
    ("Jira Done 還沒驗收", "get_uat_status"),
    ("哪些 Jira 完成但還沒驗收？", "get_uat_status"),
    ("REQ-0012 驗收狀態", "get_uat_status"),
    ("哪些需求變更", "get_change_impact"),
    ("這次修改影響哪些 API？", "get_change_impact"),
    ("延遲影響", "get_delay_impact"),
    ("哪些專案可能延期？", "get_delay_impact"),
    ("逾期", "get_overdue_tasks"),
    ("我的任務有哪些逾期？", "get_overdue_tasks"),
    ("我的待決策", "get_decisions"),
    ("指派給我的任務", "get_assigned_tasks"),
    ("我的未完成任務", "get_assigned_tasks"),
    ("哪些需求沒有測試？", "get_test_coverage"),
    ("本週專案進度", "generate_weekly_report"),
    ("Jira 工單進度", "get_jira_progress"),
    ("知識庫有沒有規格文件", "search_knowledge_base"),
    ("隨便聊聊", "get_project_status"),
]


@pytest.mark.parametrize(("question", "tool"), CASES)
def test_routes(question, tool):
    assert choose(question) == tool


def test_every_intent_is_reachable():
    assert set(VOCABULARY) == set(TOOLS) | WORKDAY_QUERIES
    assert {tool for _, tool in CASES} == set(VOCABULARY)


def test_model_receives_only_whitelisted_terms(monkeypatch):
    from app.rc import copilot

    sent = []
    monkeypatch.setattr(
        copilot, "select_readonly", lambda terms, options, _: sent.append(terms) or "get_github_activity"
    )
    assert copilot.select_tool("Show the latest commits for Contoso, password=secret") == (
        "get_github_activity"
    )
    assert sent == [["commit"]]
    assert copilot.select_tool("evaluate the capital plan") == "get_project_status"
    assert len(sent) == 1


def test_paid_routing_limited_to_editors(client, access, monkeypatch):
    from app.rc import copilot

    monkeypatch.setattr(copilot, "modes", lambda *_: {"ai": "OpenAI"})
    monkeypatch.setenv("COPILOT_MODEL_ENABLED", "true")
    monkeypatch.setattr(copilot, "select_readonly", lambda *_: "get_github_activity")
    body = {"question": "Show the latest commits", "use_model": True}
    for role in ("Viewer", "Engineer"):
        assert client.post("/api/copilot", headers=access(role), json=body).status_code == 403
    answer = client.post("/api/copilot", headers=access("PM"), json=body).json()
    assert answer["tool"] == "get_github_activity"
