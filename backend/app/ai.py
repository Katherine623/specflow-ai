import json
import re
from pathlib import Path
from typing import Annotated, Literal, Protocol

from pydantic import BaseModel, BeforeValidator, ConfigDict, ValidationError, ValidationInfo

from .db import env
from .scenarios import MAX_TEXT, SCENARIOS, clip
from .scenarios import analyze as rule_analysis

PROMPT = "v1"
RESERVED_LABEL = "sf-"
LABEL_LIMIT, LABELS_LIMIT = 100, 20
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


class AnalysisError(ValueError):
    """分析失敗。code 為固定代號，供保存與統計；訊息維持審核者可讀的簡短說明。"""

    def __init__(self, code, message=None):
        super().__init__(message or code)
        self.code = code


def _limit(size):
    """長度上限於驗證時檢查，不寫入 JSON Schema，避免結構化輸出供應商拒收。

    讀取既有版本時以 context={"stored": True} 略過，舊資料仍可開啟與比對。
    """

    def check(value, info: ValidationInfo):
        if (
            isinstance(value, str | list | tuple)
            and len(value) > size
            and not (info.context or {}).get("stored")
        ):
            unit = "characters" if isinstance(value, str) else "items"
            raise ValueError(f"at most {size} {unit}")
        return value

    check.limit = size
    return BeforeValidator(check)


Code = Annotated[str, _limit(40)]
Text = Annotated[str, _limit(MAX_TEXT)]
Label = Annotated[str, _limit(LABEL_LIMIT)]


class Item(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: Code
    content: Text
    source_reference: Text
    classification: Literal["explicit", "inferred", "proposed", "unknown"]
    review_status: Literal["pending", "edited"]


class Question(Item):
    priority: Literal["Blocking", "Important", "Optional"]
    answer: Text


class AC(Item):
    fr_id: Code
    category: Literal["normal", "exception", "permission", "boundary", "validation"]


Level = Literal["Low", "Medium", "High", "Critical"]


class Risk(Item):
    probability: Level
    impact: Level
    level: Level
    mitigation: Text
    owner: Annotated[str, _limit(200)]


class Priority(Item):
    value: Literal["Must Have", "Should Have", "Could Have", "Won't Have This Release"]


class Preview(Item):
    summary: Annotated[str, _limit(255)]
    issue_type: Label
    labels: Annotated[list[Label], _limit(LABELS_LIMIT)]


class Result(BaseModel):
    model_config = ConfigDict(extra="forbid")
    summary: Item
    objective: Item
    story: Item
    functional: Annotated[list[Item], _limit(60)]
    nonfunctional: Annotated[list[Item], _limit(30)]
    missing: Annotated[list[Item], _limit(40)]
    questions: Annotated[list[Question], _limit(40)]
    impact: Annotated[list[Item], _limit(30)]
    criteria: Annotated[list[AC], _limit(300)]
    risks: Annotated[list[Risk], _limit(20)]
    priority: Priority
    jira: Preview


def items(result):
    for key, value in result:
        for item in value if isinstance(value, list) else [value]:
            yield key, item


def given_when_then(text):
    """Given … When … Then … 各為獨立字詞且之間有內容。逐字掃描，線性時間。"""
    words = text.split()
    if not words or not text.lower().startswith("given") or words[0].lower() != "given":
        return False
    when = next((i for i in range(2, len(words)) if words[i].lower() == "when"), None)
    if when is None:
        return False
    then = next((i for i in range(when + 2, len(words)) if words[i].lower() == "then"), None)
    return then is not None and then + 1 < len(words)


def user_story(text):
    """As a … I want to … So that …，以字串搜尋取代回溯式正規表示式。"""
    low = text.lower()
    if not low.startswith("as a"):
        return False
    want = low.find("i want to", 5)
    so = low.find("so that", want + 10) if want >= 0 else -1
    return so >= 0 and len(low) > so + 7


def field_limit(model, name):
    for meta in model.model_fields[name].metadata:
        limit = getattr(getattr(meta, "func", None), "limit", None)
        if limit:
            return limit
    return None


def check_edits(old, new):
    """人工修訂只檢查改動過的欄位長度；沿用既有版本的內容即使超過目前上限也可保留。"""
    seen = {}
    for (key, prev), (_, item) in zip(items(old), items(new), strict=True):
        where = key
        if isinstance(getattr(new, key), list):
            where = f"{key}.{seen.get(key, 0)}"
            seen[key] = seen.get(key, 0) + 1
        for name in type(item).model_fields:
            value = getattr(item, name)
            if value == getattr(prev, name, None):
                continue
            if name == "labels":
                if len(value) > LABELS_LIMIT or any(len(x) > LABEL_LIMIT for x in value):
                    message = f"{where}.labels at most {LABELS_LIMIT} labels of {LABEL_LIMIT} characters"
                    raise AnalysisError("text_too_long", message)
                continue
            limit = field_limit(type(item), name)
            if limit and isinstance(value, str) and len(value) > limit:
                raise AnalysisError("text_too_long", f"{where}.{name} at most {limit} characters")


def excerpt(original, hint, limit=MAX_TEXT):
    """原文過長時，取與 hint 字元重疊最多的一句作為引文；結果一定是原文的逐字片段。"""
    if len(original) <= limit:
        return original
    wanted = _bigrams(hint)
    best, score = None, 0
    for m in SENTENCE.finditer(original):
        text = m.group().strip()
        overlap = len(wanted & _bigrams(text)) if text else 0
        if overlap > score:
            best, score = text, overlap
    return (best or original)[:limit]


# 句點後接空白才視為英文斷句，避免切開 3.5、e.g 之類的寫法。
SENTENCE = re.compile(r"(?:[^。；;！？!?.\n]|\.(?=\S))+[。；;！？!?.\n]?")


def _bigrams(text):
    low = "".join(text.lower().split())
    return {low[i : i + 2] for i in range(len(low) - 1)}


def reserved(label):
    """sf- 前綴保留給建單對帳標記，模型與人工都不可使用。"""
    return label.lower().startswith(RESERVED_LABEL)


def strip_reserved_labels(result):
    result.jira.labels = [x for x in result.jira.labels if not reserved(x)]
    return result


def validate(result, inputs, raw=True):
    refs = [inputs["original"], *inputs.get("answers", {}).values()]
    codes = set()
    for key, x in items(result):
        if not x.content.strip() or not x.id.strip() or x.id in codes:
            raise AnalysisError("invalid_item", "Invalid item or duplicate id")
        codes.add(x.id)
        if not x.source_reference.strip() or not any(x.source_reference in ref for ref in refs):
            raise AnalysisError("untraceable_source", "Untraceable source")
        if raw and (x.review_status != "pending" or (key == "questions" and x.answer)):
            raise AnalysisError("invalid_review_status", "Invalid review status")
        if key in {"impact", "priority", "risks"} and x.classification == "explicit":
            raise AnalysisError("suggestion_as_fact", "Suggestion classified as fact")
        if key == "criteria" and not given_when_then(x.content):
            raise AnalysisError("criteria_format", "Use Given / When / Then")
    if not user_story(result.story.content):
        raise AnalysisError("story_format", "Use As a / I want to / So that")
    if not (result.functional and result.risks and result.nonfunctional and result.impact):
        raise AnalysisError("section_missing", "Required section missing")
    if any(x.id != f"FR-{i:03}" for i, x in enumerate(result.functional, 1)):
        raise AnalysisError("fr_numbering", "Invalid FR numbering")
    if {x.id for x in result.functional} != {x.fr_id for x in result.criteria} or len(
        {x.category for x in result.criteria}
    ) != 5:
        raise AnalysisError("coverage_incomplete", "Incomplete coverage")
    if any(not all(y.strip() for y in (x.owner, x.mitigation)) for x in result.risks):
        raise AnalysisError("risk_fields", "Risk fields missing")
    j = result.jira
    if any(reserved(x) for x in j.labels):
        raise AnalysisError("reserved_label", "Labels starting with sf- are reserved")
    if (
        not 0 < len(j.summary.strip()) <= 255
        or "\n" in j.summary
        or not j.issue_type.strip()
        or any(not re.fullmatch(r"[\w-]{1,100}", x) for x in j.labels)
    ):
        raise AnalysisError("jira_preview", "Invalid Jira preview")
    return result


def error_code(exc):
    """把供應商與驗證例外轉成固定代號，不保存例外訊息或回應內容。"""
    if isinstance(exc, AnalysisError):
        return exc.code
    if isinstance(exc, ValidationError):
        return "output_schema"
    if isinstance(exc, json.JSONDecodeError):
        return "output_invalid_json"
    if isinstance(exc, ImportError):
        return "provider_unavailable"
    name = type(exc).__name__.lower()
    if "timeout" in name:
        return "provider_timeout"
    status = getattr(exc, "status_code", None)
    response = getattr(exc, "response", None)
    if status is None:
        status = getattr(response, "status_code", None)
    if isinstance(response, dict):
        error = str(response.get("Error", {}).get("Code", ""))
        status = 429 if "Throttl" in error else 403 if "AccessDenied" in error else status
    if status == 429:
        return "provider_rate_limited"
    if isinstance(status, int) and 400 <= status < 500:
        return "provider_rejected"
    if isinstance(status, int) and status >= 500 or "connect" in name or isinstance(exc, OSError):
        return "provider_unavailable"
    return "unexpected_error"


class Provider(Protocol):
    model: str
    trace: dict

    def generate(self, inputs: dict) -> tuple[Result, int | None, int | None]: ...


def _payload(text):
    """保留供應商原始輸出；JSON 文字以物件保存，其餘維持原字串。"""
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return text


def output_limit():
    """OpenAI 單次輸出上限。OPENAI_MAX_OUTPUT_TOKENS 預設 16000，限制於 1024–32000。"""
    try:
        value = int(env("OPENAI_MAX_OUTPUT_TOKENS", "16000"))
    except ValueError:
        value = 16000
    return max(1024, min(value, 32000))


def text_format():
    try:
        from openai.lib._parsing._responses import type_to_text_format_param
    except ImportError:  # pragma: no cover - SDK 版本調整內部結構時改用等價 Schema
        return {
            "type": "json_schema",
            "name": "Result",
            "schema": Result.model_json_schema(),
            "strict": True,
        }
    return type_to_text_format_param(Result)


def _refusal(response):
    for output in getattr(response, "output", None) or []:
        for part in getattr(output, "content", None) or []:
            if getattr(part, "type", None) == "refusal":
                return {"refusal": getattr(part, "refusal", "")}
    return None


class OpenAIProvider:
    def __init__(self):
        self.model = env("OPENAI_MODEL")
        self.trace = {}

    def generate(self, inputs):
        from openai import OpenAI

        self.trace = {}
        instructions = (Path(__file__).parent / "prompts" / (PROMPT + ".txt")).read_text(
            encoding="utf-8"
        )
        # 以 create 取得原文後自行解析：截斷或格式錯誤時仍保留原始輸出與用量。
        with OpenAI(timeout=90, max_retries=0) as client:
            response = client.responses.create(
                model=self.model,
                instructions=instructions,
                input=json.dumps(inputs, ensure_ascii=False),
                text={"format": text_format()},
                max_output_tokens=output_limit(),
                store=False,
            )
        usage = getattr(response, "usage", None)
        text = getattr(response, "output_text", "") or ""
        self.trace = {
            "raw": _payload(text) if text else _refusal(response),
            "input_tokens": getattr(usage, "input_tokens", None),
            "output_tokens": getattr(usage, "output_tokens", None),
            "model": getattr(response, "model", None),
        }
        if response.status == "incomplete":
            raise AnalysisError("output_incomplete", "Incomplete structured response")
        if response.status != "completed" or not text:
            code = "output_refused" if self.trace["raw"] else "output_missing"
            raise AnalysisError(code, "No structured response")
        result = Result.model_validate_json(text)
        return result, self.trace["input_tokens"], self.trace["output_tokens"]


def _tool_input(response):
    try:
        message = response["output"]["message"]
        for block in message["content"]:
            if isinstance(block, dict) and "toolUse" in block:
                return block["toolUse"].get("input")
        return message
    except (TypeError, KeyError, AttributeError):
        return None


class BedrockProvider:
    def __init__(self):
        self.model = env("BEDROCK_MODEL_ID")
        self.trace = {}

    def capture(self, response):
        usage = response.get("usage") if isinstance(response, dict) else None
        usage = usage if isinstance(usage, dict) else {}
        self.trace = {
            "raw": _tool_input(response),
            "input_tokens": usage.get("inputTokens"),
            "output_tokens": usage.get("outputTokens"),
        }

    def generate(self, inputs):
        self.trace = {}
        if env("APP_ENV") == "private_demo":
            from . import nova

            if self.model != nova.MODEL or env("OWNER_BEDROCK_ENABLED") != "true":
                raise AnalysisError("provider_disabled", "Private inference disabled")
            response = nova.invoke(inputs)
            self.capture(response)
            result = bedrock_result(response, nova_inputs=inputs)
            return result, self.trace["input_tokens"], self.trace["output_tokens"]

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
        self.capture(response)
        result = bedrock_result(response)
        return result, self.trace["input_tokens"], self.trace["output_tokens"]


def bedrock_result(response, nova_inputs=None):
    """截斷、攔截、工具不符或多次呼叫均不作為需求分析結果。"""
    message = "Bedrock did not return a complete structured analysis"
    try:
        output = response["output"]["message"]
        blocks = output["content"]
        stop = response["stopReason"]
        if (
            stop != "tool_use"
            or output["role"] != "assistant"
            or not isinstance(blocks, list)
            or not all(isinstance(b, dict) and len(b) == 1 for b in blocks)
        ):
            refused = stop in ("guardrail_intervened", "content_filtered")
            code = "output_incomplete" if stop == "max_tokens" else "output_refused" if refused else ""
            raise AnalysisError(code or "output_schema", message)
        (tool,) = [b["toolUse"] for b in blocks if "toolUse" in b]
        if tool["name"] != "emit_structured_analysis" or not isinstance(tool["input"], dict):
            raise AnalysisError("output_schema", message)
        if nova_inputs is not None:
            from .nova import convert

            return convert(tool["input"], nova_inputs)
        return Result.model_validate(tool["input"])
    except AnalysisError as exc:
        if exc.code.startswith("output_"):
            raise AnalysisError(exc.code, message) from None
        raise
    except (TypeError, KeyError, ValueError):
        raise AnalysisError("output_schema", message) from None


class MockProvider:
    """內建規則分析。五份參考需求沿用既定草稿；其他輸入交由 scenarios.analyze 規則引擎。"""

    model = "rules-v3"

    def generate(self, inputs):
        hit = next((e for e in EXAMPLES if e[4] == inputs["original"]), None)
        result = self.curated(inputs, hit) if hit else Result(**rule_analysis(inputs))
        self.trace = {"raw": result.model_dump(), "input_tokens": None, "output_tokens": None}
        return result, None, None

    @staticmethod
    def curated(inputs, hit):
        original = inputs["original"]
        ask, _sample, role, goal, risk, mitigation = hit[5:]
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

        questions = []
        missing = []
        for i, (level, q) in enumerate(
            [
                ("Blocking", ask),
                ("Important", "例外情境由誰處理？"),
                ("Optional", "有偏好的操作介面嗎？"),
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
        if hit == EXAMPLES[2]:
            chunks = original.rstrip("。").split("，")
        functional = [item(f"FR-{i:03}", x, "explicit", x) for i, x in enumerate(chunks[:20], 1)]
        for value in answers.values():
            functional.append(item(f"FR-{len(functional) + 1:03}", value, "explicit", value))
        scenario = SCENARIOS[EXAMPLES.index(hit)]
        criteria = []
        for i, f in enumerate(functional):
            label = f["content"][:70]
            for cat in ("normal", "exception", "permission", "boundary", "validation"):
                if i and cat != "normal":
                    continue
                if i == 0:
                    text = scenario[cat]
                elif i < len(chunks) and "second" in scenario:
                    text = scenario["second"]
                elif f["content"] == _sample:
                    text = scenario["answer"]
                else:
                    text = f"Given 已收到客戶補充條件 When 執行「{goal}」 Then 驗證「{label}」"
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
        return Result(
            summary=item("SUM", goal, "inferred"),
            objective=item("OBJ", "待確認預期解決的問題與衡量方式。", "unknown"),
            story=item(
                "US", f"As a {role}\nI want to {goal}\nSo that 我能完成相關業務流程（目的待確認）"
            ),
            functional=functional,
            nonfunctional=[item(f"NFR-{i}", x + "（待確認）", "unknown") for i, x in enumerate(nfr, 1)],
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
                clip(goal + "\n" + "\n".join(answers.values())),
                summary=re.sub(r"[\r\n]+", " ", inputs["title"]),
                issue_type="Task",
                labels=["specflow"],
            ),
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
