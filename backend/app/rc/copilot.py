"""受限的本機工具調度。工具只接收模型驗證後的參數，不執行文件中的內容。"""

import json
import re
from datetime import timedelta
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
from .risk import risks
from .trace import matrix, pct

router = APIRouter()
TOOLS = {
    "generate_weekly_report": "週報|本週|weekly|week",
    "get_delay_impact": "交期|延期影響|延遲|delay impact|delivery date|schedule slip",
    "get_change_impact": "變更|影響|impact|api|修改",
    "get_uat_status": "驗收|uat",
    "get_test_coverage": "測試|覆蓋|test|coverage",
    "get_overdue_tasks": r"逾期|延期|overdue|\blate\b|delay",
    "get_open_risks": "風險|相依|依賴|今天|risk|today|depend",
    "get_github_activity": "github|commit|pull request|開發成果|\\bpr\\b",
    "get_jira_progress": "jira|工單",
    "search_knowledge_base": "文件|知識|規格|knowledge|document|search",
    "get_requirement_details": "需求|requirement|req-",
    "get_project_status": ".",
}


# 日期、受阻與驗收問題直接查本機，維持外部模型既有工具清單。
WORKDAY_QUERIES = {
    "get_decisions": r"待決策|需要決策|哪些決策|待拍板|等我決定|待我決定|待決定|pending decisions?|decisions? (?:needed|pending|to make)",
    "get_delay_impact": "交期|可能延期|延期影響|延遲|might slip|delay impact|delivery date|schedule slip",
    "get_change_impact": "變更|影響|impact|api|修改|changed requests",
    "get_uat_status": "驗收|uat|awaiting acceptance|pending acceptance",
    "get_waiting_tasks": "卡住|卡關|受阻|等待前置|blocked|stuck|waiting on",
    "get_due_today": r"今天.*到期|今日.*到期|\bdue today",
    "get_today_focus": (
        r"今[天日](?:我)?(?:要做|該做|先|優先|重點|該先|要先|要處理|該處理|待辦|最重要|最優先|有什麼要做)"
        r"|what should i (?:do|work on) today|today.s priorities|my tasks today|what.s (?:my )?priority today"
    ),
    "get_assigned_tasks": r"指派給我|我(?:的|負責的)(?:未完成)?任務|assigned to me|\bmy (?:open )?tasks\b",
}


def choose(q):
    if (
        re.search(WORKDAY_QUERIES["get_assigned_tasks"], q, re.IGNORECASE)
        and re.search(TOOLS["get_overdue_tasks"], q, re.IGNORECASE)
        and not re.search(WORKDAY_QUERIES["get_delay_impact"], q, re.IGNORECASE)
    ):
        return "get_overdue_tasks"
    return next(
        (
            name
            for name, pattern in (*WORKDAY_QUERIES.items(), *TOOLS.items())
            if re.search(pattern, q, re.IGNORECASE)
        ),
        "get_project_status",
    )


def select_tool(question):
    # 僅送出本機白名單中匹配的詞，移除原始問題、租戶識別與所有來源內容。
    terms = [
        word
        for pattern in list(TOOLS.values())[:-1]
        for word in pattern.split("|")
        if re.search(word, question, re.IGNORECASE)
    ]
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


class Ask(Body):
    use_model: bool = False
    question: str = Field(min_length=1, max_length=700)
    tool: str | None = None
    rid: UUID | None = None
    project: str | None = Field(default=None, max_length=200)
    en: bool = False


def dispatch(s, m, body):
    q = body.question
    if body.use_model:
        check(
            not body.tool and modes(s, m)["ai"] == "OpenAI" and env("COPILOT_MODEL_ENABLED") == "true",
            "Model routing disabled",
            403,
        )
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
                filter(None, [x["status"], x["jira"], x["jira_status"], "UAT " + x["uat"]])
            ),
            "at": x["synced"] or x["changed"],
        }

    docs = []
    mine = bool(
        re.search(
            r"我的|我今天|今天我|我負責|指派給我|我該|\bmy\b|assigned to me|should i", q, re.IGNORECASE
        )
    )
    if tool in ("get_waiting_tasks", "get_overdue_tasks", "get_due_today", "get_assigned_tasks"):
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
                            "label": dim["dimension"] + " · " + dim["classification"],
                            "url": x["source"],
                            "detail": x["component"],
                            "at": mapping[str(rid)]["changed"],
                        }
                    )
            missing = (
                ", ".join(x["dimension"] for x in result["dimensions"] if not x["components"]) or missing
            )
    elif tool == "get_open_risks":
        out = risks(s, m, rows, en)["items"]
        if re.search("相依|依賴|depend", q, re.IGNORECASE):
            out = [x for x in out if x["category"] == "Dependency" or x["title"] == "dependency_delay"]
        for x in out:
            if x["requirement_id"] not in mapping:
                continue
            doc = evidence(mapping[x["requirement_id"]])
            doc["detail"] = f"{x['title']} · {x['score']}/25 · " + x["mitigation"]
            docs.append(doc)
        if docs:
            action = next(x["mitigation"] for x in out if x["requirement_id"] in mapping)

        for item in summarize(s, m)["items"]:
            if rid and item["id"] != str(rid) or body.project and item["project"] != body.project:
                continue
            if re.search("相依|依賴|depend", q, re.IGNORECASE) and "dependency" not in item["alerts"]:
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
                    f"Jira Done {sum(x['stage'] == 'done' for x in requests)}"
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
        "total": len(docs),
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
            modes(s, m)["ai"] == "OpenAI" and env("COPILOT_MODEL_ENABLED") == "true",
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
