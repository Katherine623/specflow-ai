"""只建立明確標示的工作區內容副本，既有資料不重設。"""

from uuid import UUID

from fastapi import APIRouter
from sqlalchemy import select

from ..ai import PROMPT, MockProvider, validate
from ..auth import DB, Actor, Editor, check, log
from ..db import DEMO, Analysis, Issue, Org, Project, Requirement, User, Version
from ..jira import mock_key
from ..jira_client import target
from ..requests import Input, current, find, insert, modes, record, scoped
from ..sync import apply_read
from .common import add
from .connectors import builtin, update
from .knowledge import index_document
from .models import Repo, Scenario

router = APIRouter()

EXAMPLES = {
    "delegate": ("七天代理主管報表下載", "客戶要求新增代理主管下載報表功能，代理權限有效期為七天。"),
    "reports": ("部門報表下載權限", "部門主管僅可下載所屬部門的報表。"),
    "sso": ("SSO 單一登入", "離職時須立即撤銷 SSO 工作階段。"),
    "salesforce": ("Salesforce 客戶資料同步", "同步 Salesforce 客戶案件，避免重複建單。"),
    "languages": ("多國語言功能", "介面加入日文、繁中及英文。"),
    "refund": ("退款流程", "訂單完成後七天內可申請退款。"),
    "api": ("API 規格變更", "報表 API 需驗證代理到期日。"),
    "scope": ("客戶臨時增加需求", "既有報表需在相同交期增加第二層覆核。"),
    "failure": (
        "財務報表匯出修正",
        "財務部門匯出月結報表時金額欄位格式錯誤，需修正並通過自動化測試後再發布。",
    ),
    "uat": (
        "營運報表下載功能上線",
        "營運部門主管需要下載所屬分店的月營運報表（CSV），上線前需由業務單位完成驗收。",
    ),
    "conflict": ("跨系統需求相互衝突", "身分系統要求代理權限三天，報表系統要求七天。"),
}
# 內建儲存庫名稱，對應團隊常見的服務命名。
SERVICES = {"failure": "finance-export", "uat": "ops-report-portal"}


@router.get("/workspace")
def choices(s: DB, m: Actor):
    q = (
        select(Requirement, Version.id, User.name, Project.name, Scenario.code)
        .select_from(Requirement)
        .join(User, User.id == Requirement.owner_id)
        .join(Project, Project.id == Requirement.project_id)
        .join(
            Version,
            (Version.requirement_id == Requirement.id)
            & (Version.number == Requirement.version)
            & (Version.organization_id == m.organization_id),
        )
        .outerjoin(
            Scenario,
            (Scenario.requirement_id == Requirement.id)
            & (Scenario.organization_id == m.organization_id),
        )
        .where(
            Requirement.organization_id == m.organization_id,
            Project.organization_id == m.organization_id,
        )
        .order_by(Requirement.number.desc())
    )
    items = [
        {
            "id": r.id,
            "title": r.title,
            "version": r.version,
            "vid": vid,
            "owner": owner,
            "project": project,
            "number": r.number,
            "mine": r.owner_id == m.user_id,
            "status": r.status,
            "demo": demo,
        }
        for r, vid, owner, project, demo in s.execute(q)
    ]
    return {
        "items": items,
        "scenarios": {k: x[0] for k, x in EXAMPLES.items()} if DEMO and m.demo else {},
        "demo": DEMO and m.demo,
    }


def repository(code, r):
    return "platform-team/" + SERVICES.get(code or "", "service") + "-" + str(r.number)


def provision(s, m, r, v, code, trigger="seed"):
    """建立需求對應的內建儲存庫，首次讀取為 CI 失敗的待修正狀態。"""
    name = repository(code, r)
    repo = s.scalar(scoped(Repo, m).where(Repo.name == name, Repo.mode == "Mock"))
    if not repo:
        repo = add(s, m, Repo, name=name, mode="Mock", scope="managed")
        update(s, repo, trigger, "failed_ci", f"REQ-{r.number:04}")
    return repo


@router.post("/demo/{code}")
def scenario(code: str, s: DB, m: Editor, copy_id: UUID | None = None):
    check(builtin(s, m))
    check(code in EXAMPLES, "Not found", 404)
    org = s.scalar(select(Org).where(Org.id == m.organization_id).with_for_update())
    identifier = code if not copy_id else f"{code}-{copy_id}"
    existing = s.scalar(scoped(Scenario, m).where(Scenario.code == identifier))
    if existing:
        return {"id": existing.requirement_id}
    title, original = EXAMPLES[code]
    suffix = f" · {str(copy_id)[:8]}" if copy_id else ""
    customers = {
        "sso": "曜嶺製造",
        "salesforce": "瀚川物流",
        "languages": "青岳旅業",
        "refund": "沐禾選品",
    }
    projects = {
        "sso": "員工身分整合",
        "salesforce": "客戶案件同步",
        "languages": "多語系上線",
        "refund": "售後服務入口",
        "failure": "財務匯出服務",
        "uat": "營運報表下載",
    }
    body = Input(
        title=title + suffix,
        customer=customers.get(code, "澄光零售"),
        project=projects.get(code, "營運報表交付") + suffix,
        original=original,
        source="Customer Feedback",
    )
    r = insert(s, m, body)
    add(s, m, Scenario, code=identifier, requirement_id=r.id)
    if code in ("failure", "uat"):
        check(org.jira_enabled, "Jira disabled", 403)
        provider = MockProvider()
        inputs = {
            **body.model_dump(),
            "answers": {"誰可以執行此功能？請具體說明適用範圍與成功條件。": "授權的部門主管"},
            "resolved_ids": ["Q-1"],
        }
        result, *_ = provider.generate(inputs)
        validate(result, inputs)
        a = add(
            s,
            m,
            Analysis,
            requirement_id=r.id,
            provider="Mock",
            model=provider.model,
            prompt_version=PROMPT,
            inputs=inputs,
            raw=result.model_dump(),
        )
        r.status = "Jira Created"
        v = record(s, m, r, "analysis", a.raw, a.id)
        key = mock_key(r)
        remote = target({"jira": "Mock", "project_key": modes(s, m)["project_key"]})
        issue = add(
            s,
            m,
            Issue,
            version_id=v.id,
            mode="Mock",
            remote=remote,
            key=key,
            url=remote.rsplit("/", 1)[0] + "/browse/" + key,
            status="Jira Created",
            marker="sf-" + v.id,
            scenario="success",
        )
        apply_read(s, org, issue, v, None, "seed", scenario="done" if code == "uat" else "normal")
        if code == "failure":
            provision(s, m, r, v, code)
    if code == "scope":
        r.original += "新增異動，要求手機版同步提供簽核。"
        record(s, m, r, "revise")
    if code in ("delegate", "api", "conflict"):
        index_document(
            s,
            m,
            "代理主管下載報表 API",
            '{"paths":{"/reports/delegated":{"get":{}}}}',
            "OpenAPI",
            "specs/" + code + "/openapi.json",
            mode="Mock",
        )
        index_document(
            s,
            m,
            "代理權限資料庫",
            "-- 代理主管下載報表\nCREATE TABLE delegation_grants (valid_until date);",
            "SQL",
            "specs/" + code + "/schema.sql",
            mode="Mock",
        )
        index_document(
            s,
            m,
            "歷史代理規格",
            "代理主管下載報表有效期為三天。",
            "History",
            "wiki/" + code + "/history",
            mode="Mock",
        )
    log(s, m, "demo-load", r, code=code)
    s.commit()
    return {"id": r.id}


@router.post("/demo/{rid}/repository")
def repo_demo(rid: UUID, s: DB, m: Editor):
    check(builtin(s, m))
    r = find(s, m, rid)
    item = s.scalar(scoped(Scenario, m).where(Scenario.requirement_id == r.id))
    check(item and r.status == "Jira Created", "Create a Jira issue first", 409)
    repo = provision(s, m, r, current(s, r), item.code)
    log(s, m, "demo-repository", r, repo=repo.id)
    s.commit()
    return {"id": repo.id}


@router.get("/evaluation")
def evaluation(m: Actor):
    import json

    from evaluation.rc import OUTPUT

    return (
        json.loads(OUTPUT.read_text(encoding="utf8"))
        if OUTPUT.exists()
        else {"metrics": {}, "groups": {}, "mode": "Pending"}
    )
