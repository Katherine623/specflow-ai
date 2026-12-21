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
from .briefing import ACTIONS, summarize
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
    "get_overdue_tasks": "逾期|延期|overdue|late|delay",
    "get_open_risks": "風險|相依|依賴|今天|risk|today|depend",
    "get_github_activity": "github|commit|pull request|開發成果|\\bpr\\b",
    "get_jira_progress": "jira|工單",
    "search_knowledge_base": "文件|知識|規格|knowledge|document|search",
    "get_requirement_details": "需求|requirement|req-",
    "get_project_status": ".",
}


def choose(q):
    return next(
        (name for name, pattern in TOOLS.items() if re.search(pattern, q, re.IGNORECASE)),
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
    tool = select_tool(q) if body.use_model else body.tool or choose(q)
    check(tool in TOOLS, "Unknown tool", 422)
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
    if tool == "get_delay_impact":
        suggestions = []
        for p in summarize(s, m)["projects"]:
            delay = p["delay"]
            if (
                not delay
                or (body.project and body.project != p["name"])
                or (rid and not any(x["project_id"] == p["project_id"] for x in requests))
            ):
                continue
            if not suggestions:
                suggestions = delay["advice"]
            days = delay["days"]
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
            missing = t("請選擇需求或指定 REQ 編號。", "Select a request or include a REQ number.")
        else:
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
    elif tool in ("get_open_risks", "get_overdue_tasks"):
        out = risks(s, m, rows, en)["items"]
        if tool == "get_overdue_tasks":
            out = [x for x in out if x["severity"] == "High" or x["title"] == "overdue"]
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
            if tool == "get_overdue_tasks" and not item["late"]:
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
                + f" {len(requests)} · Jira Done {sum(x['stage'] == 'done' for x in requests)} · UAT {sum(x['uat'] == 'Passed' for x in requests)}"
            )
        docs = [evidence(x) for x in requests]
    log(s, m, "copilot", tool=tool, count=len(docs), model=body.use_model)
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
