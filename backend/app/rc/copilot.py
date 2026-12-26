"""受限的本機工具調度。工具只接收模型驗證後的參數，不執行文件中的內容。"""

import json
import re
from datetime import timedelta
from typing import NamedTuple
from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter
from pydantic import Field

from ..auth import DB, Actor, check, log
from ..db import Requirement, env, now
from ..requests import find, modes, scoped
from .briefing import ACTIONS, daily_items, summarize
from .common import Body
from .connectors import summary
from .delay import ADVICE
from .impact import analyze
from .knowledge import search
from .risk import RULE_LABELS, risks
from .state import acceptance, label
from .trace import matrix, pct

router = APIRouter()
# 影響分析的面向與判定在中文回答中的名稱。
DIMENSIONS = {
    "Business": "業務",
    "Frontend": "前端",
    "Backend": "後端",
    "Database": "資料庫",
    "API": "API",
    "Security": "安全",
    "Integration": "整合",
    "Testing": "測試",
    "Schedule": "時程",
    "Dependency": "相依",
}
CLASSES = {"Confirmed": "已確認", "Inferred": "推論", "Unknown": "待確認"}


class Term(NamedTuple):
    pattern: re.Pattern
    weight: int
    label: str | None


def words(weight, *items):
    """中文以子字串比對；英文須為完整單字，可帶複數或時態字尾；re: 開頭為正規式且不外送。"""
    out = []
    for item in items:
        if item.startswith("re:"):
            source, label = item[3:], None
        elif item.isascii():
            body = r"\s+".join(map(re.escape, item.split()))
            source, label = rf"(?<![a-z0-9]){body}(?:s|es|ed|ing)?(?![a-z0-9])", item
        else:
            source, label = re.escape(item), item
        out.append(Term(re.compile(source, re.IGNORECASE), weight, label))
    return out


# 依加總分數選工具，同分時沿用下列順序。完整意圖片語最高，系統名稱與泛用詞只在沒有其他主題時勝出。
VOCABULARY = {
    "get_decisions": [
        *words(6, "待決策", "需要決策", "哪些決策", "待拍板", "等我決定", "待我決定", "待決定"),
        *words(6, "pending decision", "re:decisions? (?:needed|pending|to make)"),
    ],
    "get_delay_impact": [
        *words(6, "延期影響", "延遲影響", "可能延期", "可能延遲", "might slip", "delay impact"),
        *words(6, "schedule slip", "delivery date"),
        *words(3, "交期", "延遲", "slip", "slipped", "slipping"),
    ],
    "get_change_impact": [
        *words(6, "變更影響", "影響哪些", "change impact", "changed request"),
        *words(3, "變更", "修改", "影響", "impact", "api", "affected", "changed"),
    ],
    "get_uat_status": [
        *words(6, "待驗收", "未驗收", "沒驗收", "awaiting acceptance", "pending acceptance", "need uat"),
        *words(3, "驗收", "uat", "acceptance"),
    ],
    "get_waiting_tasks": [
        *words(5, "卡住", "卡關", "受阻", "等待前置", "blocked", "stuck", "waiting on")
    ],
    "get_due_today": [*words(7, "re:今[天日].*到期", r"re:\bdue today\b")],
    "get_today_focus": [
        *words(
            7,
            "re:今[天日](?:我)?(?:要做|該做|先|優先|重點|該先|要先|要處理|該處理|待辦|最重要|最優先|有什麼要做)",
            r"re:what should i (?:do|work on) today|today.s priorities|my tasks today"
            r"|what.s (?:my )?priority today",
        )
    ],
    "get_assigned_tasks": [
        *words(6, "指派給我", "re:我(?:的|負責的)(?:未完成)?任務", "assigned to me"),
        *words(6, r"re:\bmy (?:open )?tasks\b"),
    ],
    "generate_weekly_report": [
        *words(5, "週報", "weekly report"),
        *words(4, "本週", "weekly", "this week"),
        *words(2, "week"),
    ],
    "get_test_coverage": [
        *words(6, "沒有測試", "缺少測試", "test coverage", "lack test"),
        *words(3, "測試", "覆蓋", "test", "coverage"),
    ],
    "get_overdue_tasks": [*words(4, "逾期", "overdue"), *words(3, "延期", "late", "delay")],
    "get_open_risks": [
        *words(3, "風險", "相依", "依賴", "risk", "depend", "dependency", "dependencies"),
        *words(1, "今天", "today"),
    ],
    "get_github_activity": [*words(4, "github", "commit", "pull request", "開發成果", "pr")],
    "get_jira_progress": [*words(2, "jira", "工單")],
    "search_knowledge_base": [
        *words(3, "文件", "知識", "規格", "knowledge", "document", "documentation", "search")
    ],
    "get_requirement_details": [*words(1, "需求", "requirement", r"re:\breq-\d+")],
    "get_project_status": [*words(1, "狀態", "進度", "status", "progress")],
}
# 可交由外部模型選擇的唯讀工具，數量與名稱維持既有函式清單。
TOOLS = dict.fromkeys(
    [
        "generate_weekly_report",
        "get_delay_impact",
        "get_change_impact",
        "get_uat_status",
        "get_test_coverage",
        "get_overdue_tasks",
        "get_open_risks",
        "get_github_activity",
        "get_jira_progress",
        "search_knowledge_base",
        "get_requirement_details",
        "get_project_status",
    ]
)
# 日期、受阻與驗收問題直接查本機，不交由外部模型選路。
WORKDAY_QUERIES = frozenset(
    {
        "get_decisions",
        "get_delay_impact",
        "get_change_impact",
        "get_uat_status",
        "get_waiting_tasks",
        "get_due_today",
        "get_today_focus",
        "get_assigned_tasks",
    }
)
ORDER = list(VOCABULARY)


def scores(q):
    found = {}
    for name, vocabulary in VOCABULARY.items():
        score = sum(t.weight for t in vocabulary if t.pattern.search(q))
        if score:
            found[name] = score
    return found


def choose(q):
    found = scores(q)
    # 「我的任務有哪些逾期」查逾期工作並限定本人，不是列出全部指派任務。
    if (
        "get_assigned_tasks" in found
        and "get_overdue_tasks" in found
        and "get_delay_impact" not in found
    ):
        return "get_overdue_tasks"
    if not found:
        return "get_project_status"
    return max(found, key=lambda name: (found[name], -ORDER.index(name)))


def select_tool(question):
    # 僅送出本機白名單中匹配的詞，移除原始問題、租戶識別與所有來源內容。
    terms = sorted(
        {t.label for name in TOOLS for t in VOCABULARY[name] if t.label and t.pattern.search(question)}
    )
    if not terms:
        return "get_project_status"
    return select_readonly(terms, TOOLS, "Choose one read-only function for these intent keywords.")


def select_readonly(terms, options, instruction):
    from openai import OpenAI, OpenAIError

    functions = [
        {
            "type": "function",
            "name": name,
            "description": name.replace("_", " "),
            "strict": True,
            "parameters": {
                "type": "object",
                "properties": {},
                "required": [],
                "additionalProperties": False,
            },
        }
        for name in options
    ]
    try:
        with OpenAI(timeout=15, max_retries=0) as client:
            response = client.responses.create(
                model=env("OPENAI_MODEL"),
                store=False,
                parallel_tool_calls=False,
                instructions=instruction,
                input=" ".join(terms),
                tools=functions,
                tool_choice="required",
            )
        calls = [x for x in response.output if x.type == "function_call"]
        check(
            len(calls) == 1 and calls[0].name in options and json.loads(calls[0].arguments) == {},
            "Invalid tool selection",
            502,
        )
        return calls[0].name
    except (OpenAIError, ValueError, AttributeError, TypeError):
        check(False, "Model unavailable", 502)


def plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def overdue(s, m, rid, project, en):
    """逾期需求與未關聯需求的逾期任務，與工作總覽的「已逾期」相同；需求下的逾期任務列為補充。"""
    from .work import tasks

    def t(zh, eng):
        return eng if en else zh

    brief = summarize(s, m)
    late = [
        x
        for x in brief["items"]
        if x["late"] and (not project or x["project"] == project) and (not rid or x["id"] == str(rid))
    ]
    requests = [x for x in late if x["number"]]
    alone = [x for x in late if not x["number"]]
    ids = {x["id"] for x in requests}
    board = tasks(s, m)
    names = {x["id"]: x["name"] for x in board["members"]}
    support = [
        x
        for x in board["tasks"]
        if x["status"] != "done" and x["overdue"] and x["requirement_id"] in ids
    ]
    docs = []
    for x in late:
        days = (brief["today"] - x["due"]).days
        if x["number"]:
            label = f"REQ-{x['number']:04} · {x['title']}"
            url = "/requirements/" + x["id"] + ("?tab=delivery" if x.get("jira") else "")
        else:
            label, url = x["title"], x["url"]
        late_text = t(
            f"到期 {x['due']} · 逾期 {days} 天", f"Due {x['due']} · {plural(days, 'day')} late"
        )
        docs.append(
            {
                "label": label,
                "url": url,
                "detail": " · ".join(filter(None, [x["project"], x["owner"], late_text])),
                "at": now(),
            }
        )
    for x in support:
        late_text = t(f"任務逾期 {x['overdue']} 天", f"Task {plural(x['overdue'], 'day')} late")
        docs.append(
            {
                "label": x["title"],
                "url": "/tasks?task=" + x["id"],
                "detail": " · ".join(
                    [f"REQ-{x['number']:04}", names.get(x["assignee_id"], "—"), late_text]
                ),
                "at": x["updated_at"],
            }
        )
    text = t(f"逾期 · {len(requests)} 筆需求", "Overdue · " + plural(len(requests), "request"))
    if alone:
        text += t(f"、{len(alone)} 項任務", ", " + plural(len(alone), "task"))
    if support:
        text += t(
            f"（另有 {len(support)} 項任務逾期）", f" (plus {plural(len(support), 'overdue task')})"
        )
    return text, docs, len(late)


class Ask(Body):
    use_model: bool = False
    question: str = Field(min_length=1, max_length=700)
    tool: str | None = None
    rid: UUID | None = None
    project: str | None = Field(default=None, max_length=200)
    en: bool = False


def project_question(s, m, body):
    """使用總覽與發布門檻的同一份資料，保留回查連結。"""
    from .briefing import report, task_rows

    q = body.question.casefold()

    def t(zh, en):
        return en if body.en else zh

    release = bool(
        re.search(
            "不能發布|不能發版|無法發布|不可發布|不能上線|release block|cannot release|not ready to release",
            q,
        )
    )
    absence = bool(re.search("請假|休假|on leave|days? off|absent", q))
    collision = bool(
        re.search(
            "資源衝突|人力衝突|交期衝突|撞期|交期重疊|資源不足|resource conflict|overlap|double.book", q
        )
    )
    owners = bool(re.search("多個專案|幾個專案|兩個專案|跨案負責|multiple projects", q))
    delay = bool(re.search("可能延期|容易延誤|可能延遲|likely to slip|at risk of delay", q))
    weekly = bool(re.search("向主管|主管報告|weekly summary|management update", q))
    if not any((release, absence, collision, owners, delay, weekly)):
        return None
    scope = body.project or ""
    data = summarize(s, m)
    projects = {p["name"]: p for p in data["projects"] if not scope or p["name"] == scope}
    check(not scope or projects, "Not found", 404)
    docs = []

    def add(name, url, detail):
        docs.append({"label": name, "url": url, "detail": detail})

    def link(name):
        return "/projects?" + urlencode({"project": name})

    missing = ""
    if absence:
        people = {}
        for task in task_rows(s, m):
            if task.status == "done" or not task.owner:
                continue
            name = task.owner.casefold()
            if name and (
                name in q or re.search(r"(?<![a-z])" + re.escape(name.split()[0]) + r"(?![a-z])", q)
            ):
                people.setdefault(task.assignee_id, []).append(task)
        lookup = {x["id"]: x["project"] for x in data["items"]}
        names = {p["project_id"]: p["name"] for p in projects.values()}
        if len(people) == 1:
            for task in next(iter(people.values())):
                project = lookup.get(task.requirement_id) or names.get(task.project_id)
                if project in projects:
                    add(
                        project,
                        "/tasks?task=" + task.id,
                        f"{task.owner} · {task.title} · {task.forecast_due or task.due or '—'}",
                    )
        summary = t("請假可能影響的未完成工作", "Open work potentially affected by leave")
        missing = (
            t(
                "未核對請假日期、工時與代理人，無法推算確切延誤。",
                "Leave dates, effort and backup coverage are unknown. No delay estimate.",
            )
            if docs
            else t("請提供完整姓名並確認有未完成的任務。", "Use the full name and check for open tasks.")
        )
        action = t("確認代理人及交接順序。", "Confirm backup owners and handoffs.")
    elif collision:
        for group in data["overlaps"]:
            tasks = [x for x in group["tasks"] if x["project"] in projects]
            if len({x["project"] for x in tasks}) < 2:
                continue
            for x in tasks:
                add(
                    group["owner"] + " · " + x["project"],
                    "/tasks?task=" + x["id"],
                    f"{x['title']} · {x['target']}",
                )
        summary = t("跨案交期重疊的任務", "Tasks with overlapping project deadlines")
        action = t("先協調同週到期任務的優先順序。", "Agree priorities for tasks due in the same week.")
        missing = t("交期重疊不代表工時超載。", "Overlapping deadlines do not establish overload.")
    elif owners:
        by_owner = {}
        for p in projects.values():
            if p["status"] == "active" and p["owners"] and p["owner_id"]:
                by_owner.setdefault(p["owner_id"], []).append(p)
        for group in by_owner.values():
            if len(group) > 1:
                add(
                    group[0]["owners"][0],
                    "/projects",
                    str(len(group)) + " · " + ", ".join(p["name"] for p in group),
                )
        summary = t("同時負責多個進行中專案的人數", "People leading multiple active projects")
        action = t("核對近期里程碑。", "Review upcoming milestones.")
    elif release:
        for x in data["items"]:
            if not x.get("number") or x["project"] not in projects or not x["done"]:
                continue
            gate = projects[x["project"]]["readiness"]
            if gate["ready"]:
                continue
            gaps = [c["key"] for c in gate["checks"] if c["state"] != "ready"]
            add(
                f"REQ-{x['number']:04} · {x['title']}",
                "/uat?rid=" + x["id"],
                f"{x['project']} · SIT {x['sit']} · UAT {x['uat']} · " + ", ".join(gaps),
            )
        summary = t(
            "開發完成但專案未達發布條件的需求", "Completed development awaiting release clearance"
        )
        action = t("逐項核對發布準備與人工驗收紀錄。", "Review release checks and acceptance evidence.")
    elif delay:
        for p in sorted(
            projects.values(), key=lambda p: (not p["late"], p["nearest"] or data["today"], p["name"])
        ):
            if p["status"] != "active" or not (p["late"] or p["risk"] == "High"):
                continue
            issues = [
                x
                for x in data["items"]
                if x["project"] == p["name"] and (x["late"] or x["blocked"] or x["risk"] == "High")
            ]
            reasons = [(x.get("next_task") or x["title"]) + " · " + str(x["due"] or "—") for x in issues]
            add(
                p["name"],
                link(p["name"]),
                t("已逾期", "Overdue") if p["late"] else t("高風險", "High risk"),
            )
            docs[-1]["detail"] += " · " + " / ".join(reasons[:3])
        summary = t("需優先檢查交期的進行中專案", "Active projects to review for delay")
        action = t(
            "先查逾期工作，再看最近交期。", "Check overdue work first, then the nearest deadlines."
        )
        missing = t("依目前風險排序，沒有預測機率。", "Based on current flags. No probability estimate.")
    else:
        if projects:
            w = report(s, m, scope, None, None, facts=True)
            add(
                f"{w['from']} – {w['to']}",
                "/projects",
                t(
                    f"完成任務 {w['completed_tasks']}，逾期 {w['currently_overdue']}，待驗收 {w['awaiting_acceptance']}，待決策 {w['pending_decisions']}",
                    f"Completed tasks {w['completed_tasks']}, overdue {w['currently_overdue']}, awaiting acceptance {w['awaiting_acceptance']}, decisions {w['pending_decisions']}",
                ),
            )
            for p in projects.values():
                if p["risk"] == "High":
                    add(
                        p["name"],
                        link(p["name"]),
                        t("高風險", "High risk") + " · " + str(p["due"] or "—"),
                    )
        summary = t("近七天主管摘要與高風險專案", "Seven-day update and high-risk projects")
        action = t("在週報核對日期及決策。", "Confirm dates and decisions in the weekly report.")
    if not docs:
        action = t("目前範圍內沒有符合條件的紀錄。", "No matching records in the current scope.")
    log(s, m, "copilot", tool="project_evidence", count=len(docs), model=False)
    s.commit()
    return {
        "tool": "project_evidence",
        "conclusion": f"{summary} · {len(docs)}",
        "action": action,
        "missing": missing,
        "sources": docs[:12],
        "total": len(docs),
        "updated": now(),
    }


def dispatch(s, m, body):
    q = body.question
    if body.use_model:
        # 外部模型按用量計費，與需求分析相同僅限 PM 或管理員選用。
        check(
            not body.tool
            and m.role in ("PM", "Admin")
            and modes(s, m)["ai"] == "OpenAI"
            and env("COPILOT_MODEL_ENABLED") == "true",
            "Model routing disabled",
            403,
        )
    if not body.tool and not body.rid and not re.search(r"REQ-\d+", q, re.IGNORECASE):
        result = project_question(s, m, body)
        if result is not None:
            return result
    tool = body.tool or choose(q)
    route_by_model = body.use_model and tool not in WORKDAY_QUERIES
    if route_by_model:
        tool = select_tool(q)
    check(tool in TOOLS or tool in WORKDAY_QUERIES, "Unknown tool", 422)
    rid = body.rid
    key = re.search(r"\bREQ-(\d{1,9})\b", q, re.IGNORECASE)
    if key:
        r = s.scalar(scoped(Requirement, m).where(Requirement.number == int(key[1])))
        check(r, "Not found", 404)
        rid = r.id
    if rid:
        find(s, m, rid)
    en = body.en

    def t(zh, eng):
        return eng if en else zh

    rows = matrix(s, m, rid)
    if body.project:
        rows = [x for x in rows if x["project"] == body.project]
    mapping = {x["rid"]: x for x in rows}
    requests = list(mapping.values())
    missing = t("未列出的證據尚待核對。", "Unlisted evidence has not been verified.")
    action = t("開啟來源核對最新狀態。", "Check the linked sources.")
    summary_text = ""

    def evidence(x):
        return {
            "label": f"REQ-{x['number']:04} · " + x["title"],
            "url": "/requirements/" + x["rid"],
            "detail": " · ".join(
                filter(
                    None,
                    [
                        label(x["status"], en),
                        x["jira"],
                        label(x["jira_status"], en),
                        acceptance(x["uat"], en),
                    ],
                )
            ),
            "at": x["synced"] or x["changed"],
        }

    docs = []
    total = None
    mine = bool(
        re.search(
            r"我的|我今天|今天我|我負責|指派給我|我該|\bmy\b|assigned to me|should i", q, re.IGNORECASE
        )
    )
    if tool == "get_overdue_tasks" and not mine:
        # 與工作總覽「已逾期」同一範圍；「我的逾期任務」仍只列本人的任務。
        summary_text, docs, total = overdue(s, m, rid, body.project, en)
        missing = ""
        action = (
            t(
                "開啟需求或任務，確認負責人與新交期。",
                "Open a request or task to confirm the owner and date.",
            )
            if docs
            else t("目前沒有逾期項目。", "Nothing is overdue.")
        )
    elif tool in ("get_waiting_tasks", "get_overdue_tasks", "get_due_today", "get_assigned_tasks"):
        mine = mine or tool == "get_assigned_tasks"
        from ..db import Project
        from .work import tasks

        board = tasks(s, m)
        members = {x["id"]: x["name"] for x in board["members"]}
        by_id = {x["id"]: x for x in board["tasks"]}
        project_id = None
        if body.project:
            project_id = s.scalar(
                scoped(Project, m).with_only_columns(Project.id).where(Project.name == body.project)
            )
        for task in sorted(by_id.values(), key=lambda x: str(x["due"] or "9999")):
            if task["status"] == "done" or (mine and task["assignee_id"] != m.id):
                continue
            if body.project and (not project_id or task["project_id"] != project_id):
                continue
            if rid and task["requirement_id"] != str(rid):
                continue
            if tool == "get_overdue_tasks" and not task["overdue"]:
                continue
            if tool == "get_due_today" and task["due"] != board["today"]:
                continue
            waiting = [by_id[k] for k in task["waiting_for"]]
            if tool == "get_waiting_tasks" and not waiting and task["status"] != "blocked":
                continue
            parts = [members.get(task["assignee_id"], "—"), str(task["due"] or "—")]
            if task.get("project"):
                parts.insert(0, task["project"])
            if waiting:
                parts.append(
                    t("需先完成 ", "Waiting for ")
                    + ", ".join(
                        x["title"] + " (" + members.get(x["assignee_id"], "—") + ")" for x in waiting
                    )
                )
            if task["status"] == "blocked":
                parts.append(t("已標記受阻", "Marked blocked"))
            docs.append(
                {
                    "label": task["title"],
                    "url": "/tasks?task=" + task["id"],
                    "detail": " · ".join(parts),
                    "at": task["updated_at"],
                }
            )
        title = {
            "get_waiting_tasks": t("受阻或等待前置的任務", "Blocked or waiting"),
            "get_overdue_tasks": t("逾期任務", "Overdue tasks"),
            "get_due_today": t("今天到期的任務", "Tasks due today"),
            "get_assigned_tasks": t("未完成任務", "Open tasks"),
        }[tool]
        summary_text = (t("我負責 · ", "Assigned to me · ") if mine else "") + title + f" · {len(docs)}"
        missing = ""
        action = (
            t("開啟任務，確認負責人和交期。", "Open a task to check the owner and due date.")
            if docs
            else t("目前沒有這類待辦。", "No tasks need attention here.")
        )
    elif (
        (tool == "get_uat_status" and not re.search("jira", q, re.IGNORECASE))
        or tool in ("get_today_focus", "get_decisions")
        or (tool == "get_open_risks" and re.search("今天我最應該處理什麼", q))
    ):
        uat = tool == "get_uat_status"
        brief = summarize(s, m)
        decisions_only = tool == "get_decisions"
        rows = brief["items"] if uat else daily_items(brief, rid, body.project, mine, decisions_only)
        for item in rows:
            if uat and (not item["accept"] or item["id"] not in mapping or (mine and not item["mine"])):
                continue
            docs.append(
                {
                    "label": item["title"] if uat else item.get("next_task") or item["title"],
                    "url": "/uat?rid=" + item["id"] if uat else item["url"],
                    "detail": " · ".join(
                        filter(
                            None,
                            [
                                item["project"],
                                item["owner"],
                                str(item["due"] or "—"),
                                t("查看驗收紀錄", "Review acceptance")
                                if uat
                                else ACTIONS[item["action"]][int(en)],
                            ],
                        )
                    ),
                    "at": now(),
                }
            )
        summary_text = (
            (
                t("待驗收需求", "Awaiting acceptance")
                if uat
                else t("待決策", "Decisions needed")
                if decisions_only
                else t("今日優先事項", "Today's priorities")
            )
            + (t("（我負責或參與）", " (my work)") if mine else "")
            + f" · {len(docs)}"
        )
        action = (
            (
                t("開啟需求，確認驗收條件與結果。", "Review the criteria and results.")
                if uat
                else docs[0]["detail"]
            )
            if docs
            else t("目前沒有待處理項目。", "Nothing pending.")
        )
        missing = ""
    elif tool == "get_delay_impact":
        suggestions = []
        uncertain = 0
        outlook = re.search("可能延期|可能延遲|might slip", q, re.IGNORECASE)
        for p in summarize(s, m)["projects"]:
            delay = p["delay"]
            if (
                not delay
                or (outlook and delay["days"] == 0)
                or (body.project and body.project != p["name"])
                or (rid and not any(x["project_id"] == p["project_id"] for x in requests))
            ):
                continue
            if not suggestions:
                suggestions = delay["advice"]
            days = delay["days"]
            uncertain += int(days is None)
            detail = (
                t("待確認交期", "Date unconfirmed")
                if days is None
                else t("緩衝足夠", "Within buffer")
                if not days
                else t(
                    f"可能延遲 {days} 天",
                    "May slip by 1 day" if days == 1 else f"May slip by {days} days",
                )
            )
            docs.append(
                {
                    "label": p["name"],
                    "detail": detail,
                    "url": "/projects?" + urlencode({"project": p["name"]}),
                    "at": now(),
                }
            )
        if docs:
            summary_text = docs[0]["label"] + " · " + docs[0]["detail"]
            if outlook:
                count = len(docs) - uncertain
                summary_text = t(
                    f"預估延期 {count} 案 · 交期待確認 {uncertain} 案",
                    f"Forecast late {count} · Date unconfirmed {uncertain}",
                )
            action = (
                t("規則建議", "Rule-based advice")
                + " · "
                + " ".join(ADVICE[x][int(en)] for x in suggestions)
            )
            missing = ""
    elif tool == "search_knowledge_base":
        docs = [
            {"label": x["title"], "url": x["source"], "detail": x["quote"][:260], "at": x["updated"]}
            for x in search(s, m, q)
        ]
        summary_text = docs[0]["detail"] if docs else ""
    elif tool == "get_github_activity":
        data = summary(s, m)
        for x in data["links"]:
            if x["state"] == "Confirmed" and x["requirement_id"] in mapping:
                docs.append(
                    {
                        "label": "PR #" + str(x["pr"]),
                        "url": "/github?link=" + x["id"],
                        "detail": x["sha"],
                        "at": x["created_at"],
                    }
                )
    elif tool == "get_change_impact":
        if not rid:
            from ..db import Version
            from .models import ChangeChoice

            revisions = scoped(Version, m).where(Version.requirement_id.in_(mapping.keys()))
            edited = set(
                s.scalars(
                    revisions.with_only_columns(Version.requirement_id).where(
                        Version.action.in_(("revise", "edit"))
                    )
                )
            )
            proposed = set(
                s.scalars(
                    revisions.with_only_columns(Version.requirement_id)
                    .join(ChangeChoice, ChangeChoice.version_id == Version.id)
                    .where(ChangeChoice.organization_id == m.organization_id)
                )
            )
            for x in requests:
                if x["rid"] not in proposed | edited:
                    continue
                doc = evidence(x)
                doc["detail"] = (
                    t("有修訂紀錄", "Revision recorded")
                    if x["rid"] in edited
                    else t("有變更提案，未計入修訂", "Proposal only")
                )
                docs.append(doc)
            summary_text = t(
                f"已修訂 {len(edited)} 筆 · 僅有提案 {len(proposed - edited)} 筆",
                f"Revised {len(edited)} · Proposals only {len(proposed - edited)}",
            )
            action = t("指定 REQ 編號可查變更影響。", "Include a REQ number for impact analysis.")
            missing = ""
        else:
            check(str(rid) in mapping, "Not found", 404)
            result = analyze(s, m, rid)
            for dim in result["dimensions"]:
                for x in dim["components"][:3]:
                    docs.append(
                        {
                            "label": t(
                                DIMENSIONS.get(dim["dimension"], dim["dimension"])
                                + " · "
                                + CLASSES.get(dim["classification"], dim["classification"]),
                                dim["dimension"] + " · " + dim["classification"],
                            ),
                            "url": x["source"],
                            "detail": x["component"],
                            "at": mapping[str(rid)]["changed"],
                        }
                    )
            missing = (
                t("、", ", ").join(
                    t(DIMENSIONS.get(x["dimension"], x["dimension"]), x["dimension"])
                    for x in result["dimensions"]
                    if not x["components"]
                )
                or missing
            )
    elif tool == "get_open_risks":
        out = risks(s, m, rows, en)["items"]
        dependency = re.search(r"相依|依賴|\bdepend", q, re.IGNORECASE)
        if dependency:
            out = [x for x in out if x["category"] == "Dependency" or x["title"] == "dependency_delay"]
        for x in out:
            if x["requirement_id"] not in mapping:
                continue
            doc = evidence(mapping[x["requirement_id"]])
            name = RULE_LABELS[x["title"]][int(en)] if x["automatic"] else x["title"]
            doc["detail"] = f"{name} · {x['score']}/25 · " + x["mitigation"]
            docs.append(doc)
        if docs:
            action = next(x["mitigation"] for x in out if x["requirement_id"] in mapping)

        for item in summarize(s, m)["items"]:
            if rid and item["id"] != str(rid) or body.project and item["project"] != body.project:
                continue
            if dependency and "dependency" not in item["alerts"]:
                continue
            if not (item["late"] or item["blocked"] or item["confirm"] or item["accept"]):
                continue
            if not docs:
                action = ACTIONS[item["action"]][int(en)]
            docs.append(
                {
                    "label": item["title"],
                    "url": item["url"],
                    "detail": " · ".join(
                        [item["owner"], str(item["due"] or "—"), ACTIONS[item["action"]][int(en)]]
                    ),
                    "at": now(),
                }
            )
    else:
        if tool == "get_jira_progress":
            requests = [x for x in requests if x["jira"]]
        if tool == "get_uat_status":
            requests = [x for x in requests if x["uat"] != "Passed" and x["stage"] == "done"]
        if tool == "generate_weekly_report":
            since = now() - timedelta(days=7)
            requests = [x for x in requests if x["changed"] >= since]
        if tool == "get_test_coverage":
            gaps = {x["rid"] for x in rows if not x["cases"]}
            requests = [x for x in requests if x["rid"] in gaps]
            rate = pct(rows)["acceptance"]["value"]
            summary_text = (
                t("驗收條件覆蓋率 ", "AC coverage ")
                + (str(rate) + "%" if rate is not None else "N/A")
                + t("，缺少測試的需求 ", " · Requests with gaps ")
                + str(len(gaps))
            )
            action = t("依未涵蓋的條件產生案例草稿。", "Draft cases for uncovered criteria.")
        elif tool == "get_uat_status":
            summary_text = t("Jira 完成但尚未通過驗收的需求 ", "Done in Jira, awaiting UAT · ") + str(
                len(requests)
            )
        elif tool in ("generate_weekly_report", "get_project_status"):
            summary_text = (
                (
                    t("近七日新增或改版", "New or revised in seven days")
                    if tool == "generate_weekly_report"
                    else t("需求總數", "Requests")
                )
                + f" {len(requests)} · "
                + (
                    t("Jira 完成 ", "Jira Done ") + str(sum(x["stage"] == "done" for x in requests))
                    if any(x["jira"] for x in requests)
                    else t("未關聯 Jira", "No linked Jira issues")
                )
                + t(" · 驗收通過 ", " · UAT passed ")
                + str(sum(x["uat"] == "Passed" for x in requests))
            )
        if tool == "generate_weekly_report":
            action = t(
                "到週報選擇日期並產生中英文內容。",
                "Choose dates in Reports to draft a bilingual report.",
            )
        docs = [evidence(x) for x in requests]
    log(s, m, "copilot", tool=tool, count=len(docs), model=route_by_model)
    s.commit()
    return {
        "tool": tool,
        "conclusion": summary_text
        or (
            t("找到相關紀錄 ", "Matching records · ") + str(len(docs))
            if docs
            else t("目前沒有符合條件的可見資料。", "No matching data is visible.")
        ),
        "sources": docs[:12],
        "total": len(docs) if total is None else total,
        "updated": now(),
        "action": action,
        "missing": missing,
    }


@router.post("/copilot")
def ask(body: Ask, s: DB, m: Actor):
    return dispatch(s, m, body)


class DelayAdvice(Body):
    project_id: UUID
    use_model: bool = False


@router.post("/copilot/delay")
def delay_advice(body: DelayAdvice, s: DB, m: Actor):
    project = next(
        (p for p in summarize(s, m)["projects"] if p["project_id"] == str(body.project_id)), None
    )
    check(project, "Not found", 404)
    delay = project["delay"]
    check(delay, "Refresh project", 409)
    choices = delay["advice"]
    if body.use_model:
        check(
            m.role in ("PM", "Admin")
            and modes(s, m)["ai"] == "OpenAI"
            and env("COPILOT_MODEL_ENABLED") == "true",
            "Model routing disabled",
            403,
        )
        # 僅傳送固定的風險分類，不傳客戶、日期、工作名稱、備註或其他識別資料。
        signals = ["unknown" if delay["days"] is None else "slip" if delay["days"] else "buffer"]
        if any(x["blocked"] for x in delay["tasks"]):
            signals.append("blocked")
        if any(x["requires"] for x in delay["tasks"]):
            signals.append("dependencies")
        if delay["cycle"]:
            signals.append("cycle")
        first = select_readonly(
            signals,
            choices,
            "Prioritize one safe next step for these schedule risk signals. Never execute it.",
        )
        choices = [first] + [k for k in choices if k != first]
        log(s, m, "copilot", tool="get_delay_impact", model=True)
        s.commit()
    return {"source": "OpenAI" if body.use_model else "rules", "actions": [ADVICE[k] for k in choices]}
