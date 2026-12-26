"""建立全新隔離的虛構企業工作區。限本機預覽或東京私人站的受控初始化。"""

from datetime import timedelta

from sqlalchemy import select

from ..ai import EXAMPLES, PROMPT, LocalSeedProvider, MockProvider, validate
from ..db import DEMO, Analysis, Approval, Member, Org, Requirement, User, env, now
from ..jira_read import today
from ..requests import Input, insert, record, snapshot
from .common import add
from .knowledge import index_document
from .models import (
    AcceptanceMark,
    ChangeChoice,
    Dependency,
    ProjectPlan,
    Raid,
    Scenario,
    Task,
    TaskEvent,
)

# 分別對應需求範本、負責人、工程師、已完成工作數、近期工作交期及專案目標。
CASES = [
    (
        2,
        0,
        2,
        2,
        -1,
        9,
        "Approved",
        ["盤點身分來源", "對應員工識別碼", "驗證離職帳號停權", "稽核跨裝置登出紀錄"],
        "人資離職通知為準，收到通知後立即中止既有連線。",
        "外包同仁也需支援單一登入。",
        "外包人員由另一套名冊管理，第二階段再納入。",
        "人資事件延遲可能保留存取權",
        "由資安團隊補查離職名冊",
        "Given 員工已離職 When 再次使用原本的連線 Then 系統拒絕存取",
    ),
    (
        4,
        1,
        3,
        2,
        4,
        14,
        "Approved",
        ["確認案件欄位", "清理重複客戶資料", "串接客戶異動事件", "重送失敗批次"],
        "姓名與電話每小時同步一次，失敗批次由營運人員補送。",
        "增加跨區客戶合併。",
        "先核對各區唯一識別碼，再處理合併。",
        "重複事件會覆蓋新資料",
        "以客戶編號和更新時間檢查順序",
        "Given 同一事件已完成同步 When 再次收到相同事件 Then 不新增重複客戶",
    ),
    (
        0,
        0,
        4,
        1,
        0,
        12,
        "Pending Clarification",
        ["盤點區域報表", "確認代理主管下載範圍", "驗證跨部門權限", "營運單位核對月報"],
        "第一階段先提供部門月報，代理主管範圍等待客戶確認。",
        "代理主管在七天內也能下載報表。",
        "先核對代理名單與撤權時間，再決定上線範圍。",
        "代理人可能取得其他部門的報表",
        "先限制下載至本人部門",
        "Given 主管已登入 When 選擇其他部門 Then 不提供該部門的檔案",
    ),
    (
        1,
        1,
        2,
        4,
        0,
        5,
        "Approved",
        ["整理商品退貨規則", "更新退款申請表", "核對七日期限", "完成客服端回歸測試"],
        "一般商品開放七天內申請退款，數位商品不適用。",
        "增加自動退款功能。",
        "本期保留客服審查，待財務確認自動退款權限。",
        "不同時區可能造成退款期限誤判",
        "以訂單所在地的時間核對邊界",
        "Given 訂單完成已超過七天 When 顧客送出退款申請 Then 顯示超過申請期限",
    ),
    (
        3,
        0,
        3,
        3,
        2,
        18,
        "Pending Review",
        ["建立術語表", "匯入繁中譯文", "校對日文登入畫面", "審核首頁日文排版"],
        "首波涵蓋登入與首頁，客戶提供正式譯文。",
        "同步推出韓文版本。",
        "待客服完成韓文術語表再排期。",
        "日文字串可能被截斷",
        "檢查小螢幕與放大字體",
        "Given 使用者在登入頁 When 選擇日文 Then 顯示完整日文標籤",
    ),
]


def create_samples(s, local=False, org=None, *, private_site=False):
    if private_site:
        from ..delivery_bridge import enabled

        if local or org is not None or not DEMO or not enabled() or env("AI_MODE") != "mock":
            raise RuntimeError("Private workspace unavailable")
    if local:
        if (
            env("APP_ENV", "development") != "development"
            or env("LOCAL_PREVIEW_DATA", "false").lower() != "true"
        ):
            raise RuntimeError("Local workspace records require an isolated environment")
        if org is None:
            org = s.scalar(select(Org).where(Org.slug == "workspace"))
            if org:
                return org
            org = Org(name=env("LOCAL_ORG_NAME", "Northstar Commerce"), slug="workspace")
            s.add(org)
            s.flush()
        if s.scalar(select(Requirement).where(Requirement.organization_id == org.id)):
            return org
    elif not private_site and not (
        DEMO
        and env("APP_ENV", "development") == "development"
        and env("AI_MODE", "mock") == "mock"
        and env("JIRA_MODE", "mock") == "mock"
    ):
        raise RuntimeError("Local samples require an isolated environment")
    else:
        prior = s.scalar(select(Org).where(Org.slug == "workday"))
        if prior:
            return prior
        org = Org(name="Meridian Works", slug="workday")
        s.add(org)
        s.flush()
    members = s.scalars(
        select(Member)
        .where(Member.organization_id == org.id, Member.role != "Viewer")
        .order_by(Member.created_at)
    ).all()
    if not members:
        names = (
            [
                ("Alex Chen", "PM"),
                ("Irene Lin", "PM"),
                ("Eric Huang", "Engineer"),
                ("Kimi Wu", "Engineer"),
                ("Lena Tsai", "Engineer"),
                ("Noah Lee", "Admin"),
                ("Eva Shen", "Viewer"),
            ]
            if not local
            else [
                ("Mina Chen", "PM"),
                ("Rui Lin", "PM"),
                ("Kevin Lin", "Engineer"),
                ("Jasmine Wu", "Engineer"),
                ("Noah Lee", "Admin"),
                ("Eva Shen", "Engineer"),
            ]
        )
        for i, (name, role) in enumerate(names):
            domain = "meridian.example" if not local else "northstar.internal"
            user = User(name=name, email=f"employee{i}@{domain}")
            s.add(user)
            s.flush()
            member = Member(organization_id=org.id, user_id=user.id, role=role, demo=not local)
            s.add(member)
            s.flush()
        members = s.scalars(
            select(Member)
            .where(Member.organization_id == org.id, Member.role != "Viewer")
            .order_by(Member.created_at)
        ).all()
    elif local and len(members) < 6:
        for i, (name, role) in enumerate(
            [
                ("Mina Chen", "PM"),
                ("Rui Lin", "PM"),
                ("Kevin Lin", "Engineer"),
                ("Jasmine Wu", "Engineer"),
                ("Noah Lee", "Admin"),
            ]
        ):
            user = User(name=name, email=f"employee{len(members) + i}@northstar.internal")
            s.add(user)
            s.flush()
            s.add(Member(organization_id=org.id, user_id=user.id, role=role, demo=False))
        s.flush()
        members = s.scalars(
            select(Member)
            .where(Member.organization_id == org.id, Member.role != "Viewer")
            .order_by(Member.created_at)
        ).all()
    provider = LocalSeedProvider() if local else MockProvider()
    scenario_prefix = "workspace-" if local else "workday-"
    issue_mode = "Local" if local else "Mock"
    day = today()
    for i, case in enumerate(CASES):
        (
            index,
            lead,
            engineer,
            count,
            offset,
            end,
            status,
            work,
            decision,
            change,
            reason,
            risk,
            mitigation,
            criterion,
        ) = case
        title, customer, project, source, original, *_ = EXAMPLES[index]
        actor = members[lead]
        due = day + timedelta(days=end)
        r = insert(
            s,
            actor,
            Input(
                title=title,
                customer=customer,
                project=project,
                source=source,
                original=original,
                delivery=due,
            ),
            at=now() - timedelta(days=15 + i),
        )
        add(s, actor, Scenario, code=f"{scenario_prefix}{i}", requirement_id=r.id)
        inputs = snapshot(s, r)
        if status != "Pending Clarification":
            inputs.update(
                answers={EXAMPLES[index][5]: EXAMPLES[index][6]}, resolved_ids=["Q-1", "Q-2", "Q-3"]
            )
        result, *_ = provider.generate(inputs)
        result.criteria[0].content = criterion
        result.risks[0].content = risk
        result.risks[0].mitigation = mitigation
        validate(result, inputs)
        analysis = add(
            s,
            actor,
            Analysis,
            requirement_id=r.id,
            provider="Local" if local else "Mock",
            model=provider.model,
            prompt_version=PROMPT,
            inputs=inputs,
            raw=result.model_dump(),
        )
        r.status = status
        r.priority = result.priority.value
        v = record(s, actor, r, "analysis", analysis.raw, analysis.id)
        if status == "Approved":
            add(
                s,
                actor,
                Approval,
                version_id=v.id,
                user_id=actor.user_id,
                decision="Approved",
                review_seconds=280,
                edited=False,
            )
        add(
            s,
            actor,
            ProjectPlan,
            project_id=r.project_id,
            owner_id=actor.id,
            start=day - timedelta(days=17 + i),
            due=due,
            status="active",
            milestones=[
                {"title": work[0], "due": (day - timedelta(days=10)).isoformat(), "done": True},
                {"title": "客戶驗收", "due": due.isoformat(), "done": False},
            ],
        )
        ids = []
        for n, task in enumerate(work):
            state = "done" if n < count else "doing" if n == count and status == "Approved" else "todo"
            task_due = day + timedelta(days=-10 + 3 * n if n < count else offset + 2 * (n - count))
            owner = members[engineer] if n != count or status == "Approved" else actor
            w = add(
                s,
                actor,
                Task,
                requirement_id=r.id,
                creator_id=actor.id,
                assignee_id=owner.id,
                title=task,
                due=task_due,
                status=state,
            )
            ids.append(w.id)
            add(
                s,
                actor,
                TaskEvent,
                task_id=w.id,
                author_id=actor.id,
                comment=decision,
                revision=w.revision,
                changes={"status": [None, state]},
            )
        add(s, actor, Dependency, required_id=ids[0], task_id=ids[1])
        if index == 2:
            add(s, actor, Dependency, required_id=ids[2], task_id=ids[3])
        add(
            s,
            actor,
            Raid,
            requirement_id=r.id,
            category="Risk",
            title=risk,
            owner=s.get(User, actor.user_id).name,
            mitigation=mitigation,
            evidence=decision,
            status="Monitoring",
            probability=4 if index == 2 else 2,
            impact=4,
            due=due,
        )
        add(
            s,
            actor,
            ChangeChoice,
            version_id=v.id,
            baseline_id=v.id,
            actor_id=actor.user_id,
            option="phase",
            proposal=change,
            reason=reason,
            evidence={
                "applied": False,
                "approved": v.number if status == "Approved" else None,
                "signals": ["scope"],
                "tasks": ids,
                "checks": [criterion],
                "commits": [],
                "jira": None,
            },
        )
        add(
            s,
            actor,
            AcceptanceMark,
            version_id=v.id,
            actor_id=actor.user_id,
            code=result.criteria[0].id,
            ordinal=1,
            state="passed" if count == 4 else "pending",
            comment="客服已核對退款期限，仍需整體驗收" if count == 4 else "等待客戶驗收",
            evidence="退款申請測試紀錄 QA-481" if count == 4 else "",
            reason="",
        )
        index_document(
            s,
            members[0],
            project + " · 交付會議",
            f"需求：{title}\n決議：{decision}\n待辦：{mitigation}\n風險：{risk}",
            "Meeting",
            access="private",
            mode=issue_mode,
            meta={"project_id": r.project_id, "decision": decision},
        )
    s.commit()
    return org
