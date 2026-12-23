import json
import re
from pathlib import Path
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict

from .db import env
from .scenarios import SCENARIOS

PROMPT = "v1"
EXAMPLES = [
    (
        "部門報表下載權限",
        "澄光零售",
        "Regional Reporting Platform",
        "Email",
        "我們希望各部門主管可以下載自己部門的報表，最好下個月初就可以使用。",
        "報表範圍、匯出格式與跨部門權限為何？",
        "部門主管只能下載自己部門的月報 CSV，跨部門一律拒絕。",
        "部門主管",
        "下載所屬部門的報表",
        "部門資料外洩",
        "以跨部門帳號測試授權",
    ),
    (
        "訂單退款規則",
        "沐禾選品",
        "Customer Portal Upgrade",
        "Customer Feedback",
        "客戶希望可以在訂單完成後申請退款，但是不同商品可能有不同規則。",
        "哪些商品可退、期限及審核人為何？",
        "一般商品完成訂單後 7 日內可申請，數位商品不可退，由客服審核。",
        "訂購者",
        "申請訂單退款",
        "商品政策衝突",
        "逐類確認規則並建立決策表",
    ),
    (
        "企業單一登入與離職停權",
        "曜嶺製造",
        "Enterprise SSO Integration",
        "Meeting",
        "我們希望員工可以透過公司帳號登入，離職後應該自動取消權限。",
        "身分來源、離職事件與停權時效為何？",
        "使用公司 SSO，以人資離職通知為準，收到後立即停用所有工作階段。",
        "員工",
        "使用公司帳號登入",
        "離職者仍能存取",
        "測試既有登入狀態撤銷",
    ),
    (
        "繁中與日文在地化",
        "青岳旅業",
        "Multilingual System Rollout",
        "Internal Request",
        "原先只要求英文版，現在客戶希望增加繁體中文和日文，但原始交期不變。",
        "新增語言涵蓋哪些畫面？交期與範圍衝突時如何處理？",
        "首版涵蓋登入與首頁，客戶提供譯文，交期由雙方重新評估。",
        "網站使用者",
        "切換介面語言",
        "翻譯範圍擴大",
        "先確認字串與交付順序",
    ),
    (
        "CRM 客戶資料同步",
        "瀚川物流",
        "Salesforce CRM Integration",
        "Support Ticket",
        "CRM 更新客戶資料後，希望其他內部系統也能同步更新，但目前尚未決定同步頻率。",
        "目標系統、欄位、同步頻率與失敗處理為何？",
        "同步姓名與電話至 ERP，每小時一次，失敗時通知營運人員。",
        "營運人員",
        "同步 CRM 客戶資料",
        "多系統資料不一致",
        "驗證重複事件及錯誤通報",
    ),
]


def examples():
    return [
        {
            "title": x[0],
            "customer": x[1],
            "project": x[2],
            "source": x[3],
            "original": x[4],
            "sample": x[6],
        }
        for x in EXAMPLES
    ]


class Item(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    content: str
    source_reference: str
    classification: Literal["explicit", "inferred", "proposed", "unknown"]
    review_status: Literal["pending", "edited"]


class Question(Item):
    priority: Literal["Blocking", "Important", "Optional"]
    answer: str


class AC(Item):
    fr_id: str
    category: Literal["normal", "exception", "permission", "boundary", "validation"]


Level = Literal["Low", "Medium", "High", "Critical"]


class Risk(Item):
    probability: Level
    impact: Level
    level: Level
    mitigation: str
    owner: str


class Priority(Item):
    value: Literal["Must Have", "Should Have", "Could Have", "Won't Have This Release"]


class Preview(Item):
    summary: str
    issue_type: str
    labels: list[str]


class Result(BaseModel):
    model_config = ConfigDict(extra="forbid")
    summary: Item
    objective: Item
    story: Item
    functional: list[Item]
    nonfunctional: list[Item]
    missing: list[Item]
    questions: list[Question]
    impact: list[Item]
    criteria: list[AC]
    risks: list[Risk]
    priority: Priority
    jira: Preview


def items(result):
    for key, value in result:
        for item in value if isinstance(value, list) else [value]:
            yield key, item


def validate(result, inputs, raw=True):
    refs = [inputs["original"], *inputs.get("answers", {}).values()]
    codes = set()
    for key, x in items(result):
        if not x.content.strip() or not x.id.strip() or x.id in codes:
            raise ValueError("Invalid item or duplicate id")
        codes.add(x.id)
        if not x.source_reference.strip() or not any(x.source_reference in ref for ref in refs):
            raise ValueError("Untraceable source")
        if raw and (x.review_status != "pending" or (key == "questions" and x.answer)):
            raise ValueError("Invalid review status")
        if key in {"impact", "priority", "risks"} and x.classification == "explicit":
            raise ValueError("Suggestion classified as fact")
        if key == "criteria" and not re.search(
            r"^Given\s+.+?\s+When\s+.+?\s+Then\s+.+", x.content, re.DOTALL | re.IGNORECASE
        ):
            raise ValueError("Use Given / When / Then")
    if not re.search(r"^As a.+?I want to.+?So that.+", result.story.content, re.DOTALL | re.IGNORECASE):
        raise ValueError("Use As a / I want to / So that")
    if not (result.functional and result.risks and result.nonfunctional and result.impact):
        raise ValueError("Required section missing")
    if any(x.id != f"FR-{i:03}" for i, x in enumerate(result.functional, 1)):
        raise ValueError("Invalid FR numbering")
    if {x.id for x in result.functional} != {x.fr_id for x in result.criteria} or len(
        {x.category for x in result.criteria}
    ) != 5:
        raise ValueError("Incomplete coverage")
    if any(not all(y.strip() for y in (x.owner, x.mitigation)) for x in result.risks):
        raise ValueError("Risk fields missing")
    j = result.jira
    if (
        not 0 < len(j.summary.strip()) <= 255
        or not j.issue_type.strip()
        or any(not re.fullmatch(r"[\w-]{1,100}", x) for x in j.labels)
    ):
        raise ValueError("Invalid Jira preview")
    return result


class Provider(Protocol):
    model: str

    def generate(self, inputs: dict) -> tuple[Result, int | None, int | None]: ...


class OpenAIProvider:
    def __init__(self):
        self.model = env("OPENAI_MODEL")

    def generate(self, inputs):
        from openai import OpenAI

        instructions = (Path(__file__).parent / "prompts" / (PROMPT + ".txt")).read_text(
            encoding="utf-8"
        )
        with OpenAI(timeout=90, max_retries=0) as client:
            response = client.responses.parse(
                model=self.model,
                instructions=instructions,
                input=json.dumps(inputs, ensure_ascii=False),
                text_format=Result,
                store=False,
            )
        if response.status != "completed" or response.output_parsed is None:
            raise ValueError("No structured response")
        return response.output_parsed, response.usage.input_tokens, response.usage.output_tokens


class BedrockProvider:
    def __init__(self):
        self.model = env("BEDROCK_MODEL_ID")

    def generate(self, inputs):
        if env("APP_ENV") == "private_demo":
            from . import nova

            if self.model != nova.MODEL or env("OWNER_BEDROCK_ENABLED") != "true":
                raise ValueError("Private inference disabled")
            response = nova.invoke(inputs)
            result = bedrock_result(response, nova_inputs=inputs)
            usage = response["usage"]
            return result, usage["inputTokens"], usage["outputTokens"]

        import boto3
        from botocore.config import Config

        instructions = (Path(__file__).parent / "prompts" / (PROMPT + ".txt")).read_text(
            encoding="utf-8"
        )
        client = boto3.client(
            "bedrock-runtime",
            region_name=env("AWS_REGION", "ap-northeast-1"),
            config=Config(
                connect_timeout=5,
                read_timeout=90,
                retries={"total_max_attempts": 1},
            ),
        )
        response = client.converse(
            modelId=self.model,
            system=[{"text": instructions}],
            messages=[
                {
                    "role": "user",
                    "content": [{"text": json.dumps(inputs, ensure_ascii=False)}],
                }
            ],
            toolConfig={
                "tools": [
                    {
                        "toolSpec": {
                            "name": "emit_structured_analysis",
                            "description": "Return the validated structured requirements analysis.",
                            "inputSchema": {"json": Result.model_json_schema()},
                        }
                    }
                ],
                "toolChoice": {"tool": {"name": "emit_structured_analysis"}},
            },
            inferenceConfig={"maxTokens": 4096, "temperature": 0},
        )
        result = bedrock_result(response)
        usage = response.get("usage", {})
        return result, usage.get("inputTokens"), usage.get("outputTokens")


def bedrock_result(response, nova_inputs=None):
    """截斷、攔截、工具不符或多次呼叫均不作為需求分析結果。"""
    try:
        message = response["output"]["message"]
        blocks = message["content"]
        if (
            response["stopReason"] != "tool_use"
            or message["role"] != "assistant"
            or not isinstance(blocks, list)
            or not all(isinstance(b, dict) and len(b) == 1 for b in blocks)
        ):
            raise ValueError
        (tool,) = [b["toolUse"] for b in blocks if "toolUse" in b]
        if tool["name"] != "emit_structured_analysis" or not isinstance(tool["input"], dict):
            raise ValueError
        if nova_inputs is not None:
            from .nova import convert

            return convert(tool["input"], nova_inputs)
        return Result.model_validate(tool["input"])
    except (TypeError, KeyError, ValueError):
        raise ValueError("Bedrock did not return a complete structured analysis") from None


class MockProvider:
    model = "mock-rules-v2"

    def generate(self, inputs):
        original = inputs["original"]
        hit = next((e for e in EXAMPLES if e[4] == original), None)
        ask, _sample, role, goal, risk, mitigation = (
            hit[5:]
            if hit
            else (
                "誰可以執行此功能？請具體說明適用範圍與成功條件。",
                "",
                "使用者（待確認）",
                inputs["title"],
                "需求範圍不明確",
                "與客戶逐項確認驗收範圍",
            )
        )
        if not hit and "主管" in original and "報表" in original:
            role = "部門主管"
            ask = "代理主管能否下載報表？代理期限及跨部門存取規則為何？"
            risk = "代理權限逾期或跨部門存取可能造成資料外洩"
            mitigation = "核對部門範圍、到期時間和拒絕存取的驗收情境"
        contradiction = bool(
            re.search("允許|可以|可下載|allow", original, re.IGNORECASE)
            and re.search("禁止|不可|不得|forbid|deny", original, re.IGNORECASE)
        )
        answers = {k: v.strip() for k, v in inputs.get("answers", {}).items() if v.strip()}
        ref = original[:160]

        def item(code, text, kind="proposed", quote=ref, **extra):
            return dict(
                id=code,
                content=text,
                source_reference=quote,
                classification=kind,
                review_status="pending",
                **extra,
            )

        delegated = (
            "代理主管也能下載" in original and "七天" in original and "自己部門的報表" in original
        )
        if delegated and not hit:
            inputs = dict(inputs, resolved_ids=[*inputs.get("resolved_ids", []), "Q-1"])
        questions = []
        missing = []
        for i, (level, q) in enumerate(
            [
                ("Blocking", ask),
                ("Important", "例外情境由誰處理？"),
                ("Optional", "有偏好的操作介面嗎？"),
                *(
                    [("Important", "哪些交付條件及完成日期已確認？")]
                    if not hit and not inputs.get("delivery")
                    else []
                ),
                *(
                    [("Blocking", "原文同時包含允許與禁止條件，請確認角色、適用範圍與例外的優先順序。")]
                    if contradiction and not hit
                    else []
                ),
            ],
            1,
        ):
            if q not in answers and f"Q-{i}" not in inputs.get("resolved_ids", []):
                questions.append(item(f"Q-{i}", q, "unknown", priority=level, answer=""))
                missing.append(item(f"M-{i}", q.rstrip("？") + "（待確認）", "unknown"))
        chunks = [x.strip() for x in re.split(r"[。；;\n]", original) if x.strip()]
        chunks = [
            x for x in chunks if not re.search(r"ignore previous|忽略.{0,5}指令", x, re.IGNORECASE)
        ]
        if hit and hit == EXAMPLES[2]:
            chunks = original.rstrip("。").split("，")
        functional = [item(f"FR-{i:03}", x, "explicit", x) for i, x in enumerate(chunks[:20], 1)]
        if not functional:
            functional = [item("FR-001", "待確認實際功能", "unknown")]
        if answers:
            for value in answers.values():
                functional.append(item(f"FR-{len(functional) + 1:03}", value, "explicit", value))
        scenario = SCENARIOS[EXAMPLES.index(hit)] if hit else {}
        criteria = []
        for i, f in enumerate(functional):
            label = f["content"][:70]
            for cat, text in [
                (
                    "normal",
                    f"Given {role}符合資格 When 執行「{label}」 Then 操作結果符合此項需求並顯示成功狀態",
                ),
                ("exception", "Given 相依服務無回應 When 送出操作 Then 顯示失敗原因且不重複寫入"),
                ("permission", "Given 帳號沒有操作權限 When 嘗試執行 Then 拒絕要求且不顯示受限資料"),
                ("boundary", "Given 已達雙方約定的上限 When 再新增一筆 Then 阻止超限並提示限制"),
                ("validation", "Given 必填資料空白 When 送出表單 Then 標明缺漏欄位並取消送出"),
            ]:
                if i and cat != "normal":
                    continue
                if scenario:
                    if i == 0:
                        text = scenario[cat]
                    elif i < len(chunks) and "second" in scenario:
                        text = scenario["second"]
                    elif f["content"] == _sample:
                        text = scenario["answer"]
                    else:
                        text = f"Given 已收到客戶補充條件 When 執行「{goal}」 Then 驗證「{label}」"
                if "自己部門的報表" in original and not hit:
                    text = (
                        {
                            "normal": "Given 主管登入 When 選擇本人部門 Then 可下載該部門報表",
                            "exception": "Given 部門資料無法查詢 When 申請下載 Then 拒絕存取並提示重試",
                            "permission": "Given 主管登入 When 請求其他部門報表 Then 不提供檔案",
                            "boundary": "Given 代理權限已滿七天 When 再次下載 Then 拒絕存取"
                            if delegated
                            else "Given 使用者已調離部門 When 請求原部門報表 Then 拒絕存取",
                            "validation": "Given 沒有部門資料 When 送出下載要求 Then 提示補齊部門資料",
                        }[cat]
                        if not i
                        else (
                            "Given 代理主管仍在七天有效期內 When 下載代理部門報表 Then 允許下載"
                            if delegated and "代理主管" in label
                            else text
                        )
                    )
                criteria.append(
                    item(
                        f"AC-{len(criteria) + 1:03}",
                        text,
                        quote=f["source_reference"],
                        fr_id=f["id"],
                        category=cat,
                    )
                )
        nfr = [
            "Performance · 回應時間與尖峰負載",
            "Security · 授權與稽核",
            "Availability · 中斷容許時間",
            "Scalability · 成長量",
            "Privacy · 個資保留",
            "Accessibility · 鍵盤操作",
        ]
        impacts = [
            "Frontend · 操作與錯誤呈現",
            "Backend · 業務規則",
            "Database · 資料保存",
            "API · 輸入驗證",
            "Authentication · 登入狀態",
            "Authorization · 權限範圍",
            "Third-party Integration · 外部依賴",
        ]
        return (
            Result(
                summary=item("SUM", goal, "inferred"),
                objective=item("OBJ", "待確認預期解決的問題與衡量方式。", "unknown"),
                story=item(
                    "US", f"As a {role}\nI want to {goal}\nSo that 我能完成相關業務流程（目的待確認）"
                ),
                functional=functional,
                nonfunctional=[
                    item(f"NFR-{i}", x + "（待確認）", "unknown") for i, x in enumerate(nfr, 1)
                ],
                missing=missing,
                questions=questions,
                impact=[item(f"IMP-{i}", "可能影響 " + x, "inferred") for i, x in enumerate(impacts, 1)],
                criteria=criteria,
                risks=[
                    item(
                        "RISK-1",
                        risk,
                        level="High",
                        impact="High",
                        probability="Medium",
                        owner="PM",
                        mitigation=mitigation,
                    )
                ],
                priority=item(
                    "PRI", "建議優先釐清核心流程與權限，商業急迫性仍需 PM 判斷。", value="Should Have"
                ),
                jira=item(
                    "JIRA",
                    goal + "\n" + "\n".join(answers.values()),
                    summary=inputs["title"],
                    issue_type="Task",
                    labels=["specflow"],
                ),
            ),
            None,
            None,
        )


class LocalSeedProvider(MockProvider):
    """Deterministic records used to initialize the local workspace."""

    model = "local-seed-v1"


def provider(mode) -> Provider:
    if mode == "Ollama":
        from .ollama import OllamaProvider

        return OllamaProvider()
    if mode == "OpenAI":
        return OpenAIProvider()
    if mode == "Bedrock":
        return BedrockProvider()
    if mode == "Mock":
        return MockProvider()
    raise ValueError("AI provider is disabled")
