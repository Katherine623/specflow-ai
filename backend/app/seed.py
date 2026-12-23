from datetime import timedelta

from sqlalchemy import select

from .ai import PROMPT, MockProvider, examples, validate
from .auth import bootstrap
from .db import DEMO, Analysis, Issue, Member, Org, Session, Usage, Version, env, now
from .jira import mock_key
from .requests import Input, insert, record
from .workflow import decision

REVISION = "（依客戶回饋修訂）"
LEGACY_REVISION = "（示範修訂）"


def refresh_wording(s):
    """舊版種子在內建工作區的修訂摘要結尾寫入舊用語，啟動時改為現行用語；其他工作區不處理。"""
    versions = s.scalars(
        select(Version).join(Org, Org.id == Version.organization_id).where(Org.slug.in_(["a", "b"]))
    )
    for v in versions:
        summary = v.result.get("summary") if isinstance(v.result, dict) else None
        content = summary.get("content") if isinstance(summary, dict) else None
        if isinstance(content, str) and content.endswith(LEGACY_REVISION):
            content = content.removesuffix(LEGACY_REVISION) + REVISION
            v.result = {**v.result, "summary": {**summary, "content": content}}
    s.commit()


def seed(s, org):
    members = s.scalars(
        select(Member)
        .where(Member.organization_id == org.id, Member.role.in_(["PM", "Admin"]))
        .order_by(Member.created_at)
    ).all()
    provider = MockProvider()
    samples = examples()
    topics = [
        "匯出銷售分析月報",
        "供應商請款通知",
        "專案成員權限管理",
        "客戶資料重複檢查",
        "批次更新訂單狀態",
        "發票明細下載",
        "案件到期提醒",
        "自訂儀表板欄位",
        "庫存不足預警",
        "差旅費用簽核",
        "產品分類搜尋",
        "歷史交易查詢",
        "建立異常登入通知",
        "多幣別報價單",
        "合約續約提醒",
        "訂單追蹤頁面",
    ]
    counts = (
        [2, 3, 6, 4, 3, 4, 7, 3, 2, 4, 6, 8, 5, 4, 2, 5, 7, 6, 3, 5, 9, 6, 4, 5, 3, 7, 8, 5, 7, 10]
        if org.slug == "a"
        else [1, 2, 1, 2, 1]
    )
    total = sum(counts)
    for day, count in enumerate(counts):
        for offset in range(count):
            index = total - org.counter - 1
            sample = samples[index % 5].copy()
            answer = sample.pop("sample")
            if index > 4:
                topic = topics[index % len(topics)]
                sample.update(
                    title=topic, original=f"希望營運同仁可以使用「{topic}」功能，請協助確認資料範圍。"
                )
                answer = "由營運同仁使用，只能處理所屬分公司的資料。"
            m = members[(index // 2) % len(members)]
            at = now() - timedelta(days=len(counts) - 1 - day, minutes=(count - offset) * 7)
            r = insert(s, m, Input(**sample), at)
            state = [
                "Pending Review",
                "Jira Created",
                "Pending Clarification",
                "Approved",
                "Draft",
                "Jira Created",
                "Pending Review",
                "Approved",
                "Jira Created",
                "Approved",
                "Pending Review",
                "Jira Created",
                "Draft",
                "Approved",
                "Pending Clarification",
                "Jira Created",
                "Pending Review",
                "Approved",
                "Jira Created",
                "Approved",
            ][index % 20]
            if state == "Draft":
                s.flush()
                continue
            inputs = {**sample, "answers": {}}
            result, *_ = provider.generate(inputs)
            if state != "Pending Clarification":
                inputs["answers"][result.questions[0].content] = answer
                result, *_ = provider.generate(inputs)
            result.priority.value = [
                "Must Have",
                "Should Have",
                "Could Have",
                "Should Have",
                "Won't Have This Release",
                "Must Have",
                "Should Have",
            ][index % 7]
            validate(result, inputs)
            a = Analysis(
                organization_id=org.id,
                requirement_id=r.id,
                provider="Mock",
                model=provider.model,
                prompt_version=PROMPT,
                inputs=inputs,
                raw=result.model_dump(),
                created_at=at + timedelta(minutes=1),
            )
            s.add(a)
            s.flush()
            s.add(Usage(organization_id=org.id, analysis_id=a.id, latency_ms=0))
            r.priority = result.priority.value
            r.status = state
            v = record(s, m, r, "analysis", result.model_dump(), a.id, at + timedelta(minutes=2))
            if state in ("Approved", "Jira Created"):
                if index % 6 == 1:
                    result.summary.content += REVISION
                    result.summary.review_status = "edited"
                    v = record(s, m, r, "edit", result.model_dump(), a.id, at + timedelta(minutes=3))
                when = min(
                    at + timedelta(minutes=30 + index * 13 % 540), now() - timedelta(minutes=index + 1)
                )
                decision(s, m, r, v, True, when)
                r.status = state
                r.updated_at = when
                if state == "Jira Created":
                    s.add(
                        Issue(
                            organization_id=org.id,
                            version_id=v.id,
                            mode="Mock",
                            marker="sf-" + v.id,
                            status=state,
                            key=mock_key(r),
                            url="mock://local/browse/" + mock_key(r),
                            remote="mock://local/DEMO",
                            scenario="success",
                            created_at=when,
                        )
                    )
            s.flush()
    s.commit()


if __name__ == "__main__":
    with Session() as s:
        bootstrap(s)
        if DEMO:
            if (
                env("APP_ENV", "development") == "development"
                and env("AI_MODE", "mock") == "mock"
                and env("JIRA_MODE", "mock") == "mock"
            ):
                from .rc.workday import create_samples

                create_samples(s)
            for org in s.scalars(select(Org).where(Org.slug.in_(["a", "b"]), Org.counter == 0)):
                seed(s, org)
            refresh_wording(s)
        from .sync import backfill

        backfill(s)
