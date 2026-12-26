"""整合中心：Salesforce、Confluence、Jira 與 GitHub 的連線狀態和最新動態。

動態全部由既有資料表推導（客戶案件、知識文件、工單同步紀錄與儲存庫資料），不另建資料表。
同步沿用各系統的內建連線流程，保留租戶範圍、稽核紀錄、修訂與鎖定方式。
"""

import re
from collections import defaultdict
from datetime import date, datetime, timedelta
from urllib.parse import urlencode

from fastapi import APIRouter, HTTPException
from sqlalchemy import delete, func, or_, select

from ..auth import DB, Actor, Admin, Editor, check, log
from ..db import (
    DEMO,
    Audit,
    Delivery,
    Issue,
    Member,
    Org,
    Project,
    Requirement,
    StatusHistory,
    SyncRun,
    Version,
)
from ..jira_read import read_mock, stage_for, today
from ..requests import scoped
from ..sync import apply_read, lock_linked, unavailable
from .common import utc
from .connectors import builtin, update
from .knowledge import embedding, index_document, similar
from .models import Chunk, Document, Link, Repo, Report, RepoSync, Scenario, Source
from .readiness import FAILURES
from .sources import CASE_ID, PAGE_TITLE, page_source, page_text, sync_crm
from .state import label
from .workspace import EXAMPLES, provision, repository
from .workspace import scenario as load_scenario

router = APIRouter()
SYSTEMS = {"salesforce": "Salesforce", "confluence": "Confluence", "jira": "Jira", "github": "GitHub"}
PAGE = "3604481"
# Jira 同步依序推進交付狀態，第一次為交期延誤。
CYCLE = ("delayed", "blocked", "testing", "done", "reopened")
NOTHING = "Nothing new to sync"
CASE_STATUS = {"New": "新建", "Working": "處理中", "Escalated": "已升級", "Closed": "已結案"}
CASE_PRIORITY = {"High": "高", "Medium": "中", "Low": "低"}
# CI 流程、工作與結果在中文動態中的名稱；未列出的名稱保留原文。
WORKFLOWS = {"Managed project CI": "專案 CI 流程"}
JOBS = {
    "build": "建置",
    "test": "測試",
    "tests": "測試",
    "unit": "單元測試",
    "integration": "整合測試",
    "e2e": "端對端測試",
    "lint": "程式檢查",
    "security": "安全掃描",
    "deploy": "部署",
    "job": "工作",
}
RESULTS = {
    "failure": "執行失敗",
    "timed_out": "執行逾時",
    "cancelled": "執行已取消",
    "action_required": "等待核准",
    "startup_failure": "無法啟動",
    "stale": "結果已過期",
}
READ_ERRORS = {
    "rate_limited": ("服務限流，稍後自動重試", "Rate limited. Retrying automatically."),
    "network": ("連線中斷，稍後自動重試", "Connection lost. Retrying automatically."),
    "upstream": ("服務暫時無法回應，稍後重試", "Service unavailable. Retrying later."),
}
OFFLINE = {
    "salesforce": ("此工作區尚未連線 Salesforce", "Salesforce isn't connected to this workspace"),
    "confluence": ("此工作區尚未連線 Confluence", "Confluence isn't connected to this workspace"),
    "jira": ("此工作區尚未連線 Jira", "Jira isn't connected to this workspace"),
    "github": ("此工作區尚未連線 GitHub", "GitHub isn't connected to this workspace"),
}


# 內建儲存庫由 provision 命名；舊版名稱以情境代碼開頭。
PROVISIONED = re.compile(r"platform-team/.+|demo/(?:" + "|".join(EXAMPLES) + r")-\d+")
# 重設時還原的工單快照欄位。
SNAPSHOT = (
    "key",
    "summary",
    "status",
    "category",
    "category_key",
    "stage",
    "assignee",
    "priority",
    "due_date",
    "remote_updated_at",
    "resolution",
    "url",
    "sync_state",
    "last_synced_at",
    "next_sync_at",
    "retry_after",
    "failures",
    "error_code",
)


def job_name(name):
    return JOBS.get(name.casefold(), name)


def reset_at(s, m):
    """最近一次重設整合中心的時間；之前的動態不再列出，故事從頭開始。"""
    return s.scalar(
        scoped(Audit, m)
        .with_only_columns(func.max(Audit.created_at))
        .where(Audit.action == "integration-reset")
    )


def after(value, cutoff):
    return bool(value) and (not cutoff or value > cutoff)


def switchable(m):
    """可在工作區設定開關內建工單追蹤，與設定頁顯示開關的條件相同。"""
    return DEMO and m.demo


def connected(s, m, key):
    if not builtin(s, m):
        return False
    return key != "jira" or s.get(Org, m.organization_id).jira_enabled


def plural(n, word, many=None):
    return f"{n} " + (word if n == 1 else many or word + "s")


def iso(value):
    return value.isoformat(timespec="microseconds") + "Z" if value else None


def clean(text):
    """舊版內建資料的識別碼改用正式格式顯示。"""
    text = re.sub(r"\bMOCK-0*(\d+)-(\d+)\b", lambda x: "SPEC-" + x[1] + x[2].zfill(2), str(text or ""))
    return re.sub(r"\bdemo/", "workspace/", re.sub(r"\bDEMO-(\d+)\b", r"SPEC-\1", text))


def link(href, label, label_en):
    return {"kind": "link", "href": href, "label": label, "label_en": label_en}


def event(key, system, at, title, detail, action=None):
    """title 與 detail 皆為（中文, 英文）。"""
    return {
        "id": key,
        "system": system,
        "title": clean(title[0]),
        "title_en": clean(title[1]),
        "detail": clean(detail[0]),
        "detail_en": clean(detail[1]),
        "at": at,
        "action": action,
    }


def serialize(item):
    return {**item, "at": iso(item["at"])}


def parse(value):
    try:
        return utc(value)
    except (TypeError, ValueError):
        return None


def salesforce(s, m, day):
    rows = s.scalars(scoped(Source, m).where(Source.provider == "Salesforce")).all()
    linked = {x.requirement_id for x in rows if x.requirement_id}
    reqs = (
        {r.id: r for r in s.scalars(scoped(Requirement, m).where(Requirement.id.in_(linked)))}
        if linked
        else {}
    )
    events = []
    for x in rows:
        data = x.data
        first = x.history[0] if x.history else data
        name = data.get("title") or data.get("number") or "Salesforce"
        account = data.get("account")
        zh = name + (f"（{account}）" if account else "")
        en = name + (f" ({account})" if account else "")
        number = data.get("number") or ""
        r = reqs.get(x.requirement_id)
        action = (
            link("/requirements/" + r.id, "查看需求", "Open requirement")
            if r
            else {
                "kind": "post",
                "path": f"/api/crm/{x.id}/draft?confirm=true",
                "label": "轉成需求",
                "label_en": "Create requirement",
            }
        )
        status = first.get("status") or ""
        priority = first.get("priority") or ""
        events.append(
            event(
                f"salesforce:{x.id}:new",
                "salesforce",
                x.created_at,
                ("新客訴案件：" + zh, "New customer case: " + en),
                (
                    " · ".join(
                        filter(
                            None,
                            [
                                "案件 " + number,
                                priority and "優先 " + CASE_PRIORITY.get(priority, priority),
                                CASE_STATUS.get(status, status),
                            ],
                        )
                    ),
                    " · ".join(
                        filter(None, ["Case " + number, priority and priority + " priority", status])
                    ),
                ),
                action,
            )
        )
        if x.history:
            before, after = x.history[-1].get("status") or "—", data.get("status") or "—"
            events.append(
                event(
                    f"salesforce:{x.id}:update:{len(x.history)}",
                    "salesforce",
                    parse(data.get("modified")) or x.updated_at,
                    (
                        f"客訴案件更新：{name}（{CASE_STATUS.get(after, after)}）",
                        f"Case updated: {name} ({after})",
                    ),
                    (
                        f"案件 {number} · {CASE_STATUS.get(before, before)} → {CASE_STATUS.get(after, after)}",
                        f"Case {number} · {before} → {after}",
                    ),
                    action,
                )
            )
        if r:
            events.append(
                event(
                    f"salesforce:{x.id}:requirement",
                    "salesforce",
                    r.created_at,
                    (
                        f"已轉成需求：REQ-{r.number:04} {r.title}",
                        f"Converted to requirement: REQ-{r.number:04} {r.title}",
                    ),
                    (f"來自 Salesforce 案件 {number}", f"From Salesforce case {number}"),
                    action,
                )
            )
    last = s.scalar(
        scoped(Audit, m).with_only_columns(func.max(Audit.created_at)).where(Audit.action == "crm-sync")
    )
    done = len(linked)
    summary = (
        (
            f"{len(rows)} 筆客訴案件 · {done} 筆已轉成需求",
            plural(len(rows), "customer case") + f" · {done} converted to requirements",
        )
        if rows
        else ("尚未同步客訴案件", "No customer cases synced yet")
    )
    return events, last, summary


def pages(s, m):
    """自己或團隊可見的 Confluence 頁面，連線中的外部頁面由知識庫逐次核對，不在此列出。"""
    return scoped(Document, m).where(
        Document.kind == "Confluence",
        Document.mode != "Live",
        or_(Document.access == "team", Document.owner_id == m.user_id),
    )


def confluence(s, m, day):
    docs = s.scalars(pages(s, m).order_by(Document.created_at.desc())).all()
    related = {(x.metadata_json or {}).get("related") for x in docs} - {None}
    known = (
        set(
            s.scalars(
                scoped(Requirement, m)
                .with_only_columns(Requirement.id)
                .where(Requirement.id.in_(related))
            )
        )
        if related
        else set()
    )
    events = []
    for doc in docs:
        meta = doc.metadata_json or {}
        version = meta.get("revision") or doc.revision
        if meta.get("related") in known:
            action = link("/requirements/" + meta["related"], "檢查相關需求", "Review requirement")
        elif doc.active:
            action = link("/knowledge?doc=" + doc.id, "查看規格頁", "Open page")
        else:
            action = None
        if meta.get("change"):
            title = (
                f"規格頁更新：{doc.title}（第 {version} 版）",
                f"Page updated: {doc.title} (version {version})",
            )
            detail = (meta["change"], meta.get("change_en") or meta["change"])
        else:
            title = (
                f"匯入規格頁：{doc.title}（第 {version} 版）",
                f"Page imported: {doc.title} (version {version})",
            )
            detail = (doc.body[:160], meta.get("summary_en") or doc.body[:160])
        events.append(event(f"confluence:{doc.id}", "confluence", doc.created_at, title, detail, action))
    active = [x for x in docs if x.active]
    if active:
        count = len({x.source for x in active})
        version = (active[0].metadata_json or {}).get("revision") or active[0].revision
        summary = (
            f"{count} 份規格頁 · 最新第 {version} 版",
            plural(count, "page") + f" · latest version {version}",
        )
    else:
        summary = ("尚未匯入規格頁", "No pages imported yet")
    return events, docs[0].created_at if docs else None, summary


def describe(run, change, current, day, name):
    """依同步結果與狀態變化描述工單動態；目前狀態只套用在該工單最新一次同步。"""
    if run.outcome in ("failed", "rate_limited"):
        return (f"Jira 同步失敗：{name}", f"Jira sync failed: {name}"), READ_ERRORS.get(
            run.code, ("讀取失敗，請稍後再試", "Read failed. Try again later.")
        )
    if run.outcome == "stale":
        return None
    if run.trigger == "created":
        status = current.status if current else (change.status if change else "—")
        return (f"Jira 工單已建立：{name}", f"Jira issue created: {name}"), (label(status), status)
    if current and current.stage != "done" and current.due_date and current.due_date < day:
        late = (day - current.due_date).days
        return (
            (f"Jira 交期延誤：{name}", f"Jira issue overdue: {name}"),
            (
                f"{label(current.status)} · 已逾期 {late} 天（到期 {current.due_date}）",
                f"{current.status} · " + plural(late, "day") + f" overdue (due {current.due_date})",
            ),
        )
    if change:
        stage = stage_for(
            change.status, {"Done": "done", "In Progress": "indeterminate"}.get(change.category, "new")
        )
        zh = f"{label(change.previous) or '—'} → {label(change.status)}"
        en = f"{change.previous or '—'} → {change.status}"
        if stage == "done":
            return (
                (f"Jira 工單已完成：{name}", f"Jira issue done: {name}"),
                (
                    zh + " · 開發完成，仍需業務驗收才算交付",
                    en + " · Development done; UAT still required",
                ),
            )
        if stage == "blocked":
            return (
                (f"Jira 工單受阻：{name}", f"Jira issue blocked: {name}"),
                (zh + " · 請確認阻礙與負責人", en + " · Confirm the blocker and owner"),
            )
        if stage == "testing":
            return (
                (f"Jira 工單待測試：{name}", f"Jira issue ready for QA: {name}"),
                (zh + " · 請安排測試", en + " · Schedule testing"),
            )
        if change.status.casefold() == "reopened":
            return (
                (f"Jira 工單重新開啟：{name}", f"Jira issue reopened: {name}"),
                (zh + " · 請重新確認交期", en + " · Confirm the new due date"),
            )
        return (f"Jira 狀態更新：{name}", f"Jira status changed: {name}"), (zh, en)
    if "due_date" in (run.changes or []):
        due = str(current.due_date) if current and current.due_date else "—"
        return (
            (f"Jira 交期調整：{name}", f"Jira due date changed: {name}"),
            (
                f"到期日 {due}" if current else "到期日已更新",
                f"Due {due}" if current else "Due date updated",
            ),
        )
    return None


def jira(s, m, day):
    oid = m.organization_id
    rows = s.execute(
        select(SyncRun, Issue.key, Requirement.id, Requirement.title)
        .join(Issue, (Issue.id == SyncRun.issue_id) & (Issue.organization_id == oid))
        .join(Version, (Version.id == Issue.version_id) & (Version.organization_id == oid))
        .join(
            Requirement,
            (Requirement.id == Version.requirement_id) & (Requirement.organization_id == oid),
        )
        .where(
            SyncRun.organization_id == oid,
            SyncRun.trigger != "seed",
            SyncRun.outcome != "unchanged",
        )
        .order_by(SyncRun.created_at.desc())
        .limit(40)
    ).all()
    snapshots = s.execute(
        scoped(Delivery, m)
        .join(Issue, (Issue.id == Delivery.issue_id) & (Issue.organization_id == oid))
        .where(Issue.status == "Jira Created", Issue.key.is_not(None))
    ).scalars()
    current = {d.issue_id: d for d in snapshots}
    changes = (
        {
            h.run_id: h
            for h in s.scalars(
                scoped(StatusHistory, m).where(StatusHistory.run_id.in_([x[0].id for x in rows]))
            )
        }
        if rows
        else {}
    )
    events = []
    for run, key, rid, title in rows:
        d = current.get(run.issue_id)
        latest = d if d and d.run_number == run.ordinal else None
        text = describe(run, changes.get(run.id), latest, day, f"{key} {title}")
        if text:
            events.append(
                event(
                    f"jira:{run.id}",
                    "jira",
                    run.created_at,
                    *text,
                    link(f"/requirements/{rid}?tab=delivery", "查看交付狀態", "Open delivery status"),
                )
            )
    late = sum(bool(d.stage != "done" and d.due_date and d.due_date < day) for d in current.values())
    finished = sum(d.stage == "done" for d in current.values())
    summary = (
        (
            f"{len(current)} 張工單 · 逾期 {late} · 開發完成 {finished}",
            plural(len(current), "issue") + f" · {late} overdue · {finished} development done",
        )
        if current
        else ("尚無同步中的工單", "No issues synced yet")
    )
    last = max((d.last_synced_at for d in current.values() if d.last_synced_at), default=None)
    return events, last, summary


def failing(repo):
    runs = sorted(repo.data.get("runs", []), key=lambda x: (x.get("id") or 0, x.get("attempt") or 0))
    if not runs:
        return False
    latest = runs[-1]
    return latest.get("result") in FAILURES or any(
        j.get("result") in FAILURES for j in latest.get("jobs", [])
    )


def owners(s, m, ids):
    """儲存庫最近一次未被退回的關聯需求與專案。"""
    oid = m.organization_id
    rows = s.execute(
        select(Link.repo_id, Requirement.id, Project.name)
        .join(Version, (Version.id == Link.version_id) & (Version.organization_id == oid))
        .join(
            Requirement,
            (Requirement.id == Version.requirement_id) & (Requirement.organization_id == oid),
        )
        .join(Project, (Project.id == Requirement.project_id) & (Project.organization_id == oid))
        .where(Link.organization_id == oid, Link.repo_id.in_(ids), Link.state != "Rejected")
        .order_by(Link.created_at)
    ).all()
    return {repo: (rid, project) for repo, rid, project in rows}


def github(s, m, day):
    repos = {x.id: x for x in s.scalars(scoped(Repo, m).where(Repo.scope == "managed"))}
    targets = owners(s, m, list(repos)) if repos else {}
    events = []
    for repo in repos.values():
        target = targets.get(repo.id)
        action = (
            link(
                "/projects?" + urlencode({"project": target[1], "view": "readiness"}),
                "查看發版準備",
                "Review release readiness",
            )
            if target
            else link("/github", "查看 GitHub 動態", "Open GitHub activity")
        )
        for run in repo.data.get("runs", []):
            at = parse(run.get("started"))
            if not at:
                continue
            jobs = run.get("jobs") or []
            broken = [j.get("name") or "job" for j in jobs if j.get("result") in FAILURES]
            pr = run.get("pr") or []
            ref = f"PR #{pr[0]}" if pr else (run.get("sha") or "")[:7]
            name = run.get("name") or "CI"
            zh = f"{WORKFLOWS.get(name, name)} · {ref}"
            en = f"{name} · {ref}"
            if run.get("result") in FAILURES or broken:
                result = run.get("result") or ""
                title = (f"CI 失敗：{repo.name}", f"CI failed: {repo.name}")
                names = "、".join(map(job_name, broken))
                detail = (
                    zh
                    + " · "
                    + (
                        names + (" " if names[-1].isascii() else "") + "未通過"
                        if broken
                        else RESULTS.get(result, result)
                    )
                    + "，發版檢查已阻擋",
                    en + f" · {', '.join(broken) or result} failed; release is blocked",
                )
            elif run.get("status") != "completed":
                title = (f"CI 執行中：{repo.name}", f"CI running: {repo.name}")
                detail = (zh, en)
            elif run.get("result") == "success":
                title = (f"CI 通過：{repo.name}", f"CI passed: {repo.name}")
                detail = (
                    zh + f" · {len(jobs)} 項工作全部通過",
                    en + " · all " + plural(len(jobs), "job") + " passed",
                )
            else:
                continue
            key = f"github:{repo.id}:run:{run.get('id')}:{run.get('attempt') or 1}"
            events.append(event(key, "github", at, title, detail, action))
        for pull in repo.data.get("pulls", []):
            at = parse(pull.get("updated"))
            if pull.get("merged") and at:
                events.append(
                    event(
                        f"github:{repo.id}:pr:{pull.get('number')}",
                        "github",
                        at,
                        (
                            f"PR #{pull.get('number')} 已合併：{repo.name}",
                            f"PR #{pull.get('number')} merged: {repo.name}",
                        ),
                        (pull.get("title") or "—", pull.get("title") or "—"),
                        action,
                    )
                )
    for sync in s.scalars(
        scoped(RepoSync, m)
        .where(RepoSync.outcome.in_(("failed", "queued")))
        .order_by(RepoSync.created_at.desc())
        .limit(20)
    ):
        repo = repos.get(sync.repo_id)
        if not repo:
            continue
        if sync.outcome == "queued":
            title = (f"收到 GitHub 通知：{repo.name}", f"GitHub update received: {repo.name}")
            detail = ("已排入下一次同步", "Queued for the next sync")
        else:
            title = (f"GitHub 同步失敗：{repo.name}", f"GitHub sync failed: {repo.name}")
            detail = READ_ERRORS.get(sync.code, ("稍後自動重試", "Retrying automatically."))
        events.append(event(f"github:sync:{sync.id}", "github", sync.created_at, title, detail))
    broken = sum(failing(x) for x in repos.values())
    summary = (
        (
            f"{len(repos)} 個儲存庫 · CI 失敗 {broken}",
            plural(len(repos), "repository", "repositories") + f" · {broken} failing CI",
        )
        if repos
        else ("尚未連結儲存庫", "No repositories connected yet")
    )
    last = max((x.synced for x in repos.values() if x.synced), default=None)
    return events, last, summary


FEEDS = {"salesforce": salesforce, "confluence": confluence, "jira": jira, "github": github}


@router.get("/hub")
def hub(s: DB, m: Actor):
    autostart(s, m)
    day = today()
    cutoff = reset_at(s, m)
    from ..delivery_bridge import owner
    from ..requests import modes
    from .sources import settings

    private = owner(s.get(Org, m.organization_id).slug, m)
    providers = settings(s, m) if private else {}
    systems, events = [], []
    for key, name in SYSTEMS.items():
        found, last, summary = FEEDS[key](s, m, day)
        last = last if after(last, cutoff) else None
        active = connected(s, m, key)
        configured = private and (
            (modes(s, m)["jira"] == "Live" and s.get(Org, m.organization_id).jira_enabled)
            if key == "jira"
            else providers.get(key.upper(), {}).get("configured", False)
        )
        if configured and key == "confluence":
            last = s.scalar(
                scoped(Audit, m)
                .with_only_columns(func.max(Audit.created_at))
                .where(Audit.action == "wiki-import")
            )
            summary = (
                "開啟知識庫，查看有權限讀取的規格。",
                "Open the knowledge base to view accessible specifications.",
            )
        elif not active and not configured:
            summary = (
                ("Jira 已在工作區設定中停用", "Jira is turned off in workspace settings")
                if key == "jira" and switchable(m)
                else OFFLINE[key]
            )
        systems.append(
            {
                "key": key,
                "name": name,
                "status": "configured" if configured else "active" if active else "not_configured",
                "last_sync": iso(last),
                "summary": summary[0],
                "summary_en": summary[1],
            }
        )
        events.extend(x for x in found if after(x["at"], cutoff))
    events.sort(key=lambda x: (x["at"], x["id"]), reverse=True)
    return {"systems": systems, "events": [serialize(x) for x in events[:30]]}


def pick(s, m, system, key):
    found = next((x for x in FEEDS[system](s, m, today())[0] if x["id"] == key), None)
    check(found, NOTHING, 409)
    return serialize(found)


def sync_salesforce(s, m):
    result = sync_crm(s, m, "Mock")
    check(result["changes"], NOTHING, 409)
    case = s.scalar(
        scoped(Source, m).where(
            Source.provider == "Salesforce", Source.mode == "Mock", Source.external == CASE_ID
        )
    )
    key = f"salesforce:{case.id}:" + (f"update:{len(case.history)}" if case.history else "new")
    return pick(s, m, "salesforce", key)


def related(s, m, text):
    """與規格頁最相近的需求：先要求關鍵詞重疊，再合併概念向量；同分取較新的需求。"""
    page = embedding(text)
    best = None
    for r in s.scalars(scoped(Requirement, m).order_by(Requirement.number.desc())):
        body = r.title + " " + r.original
        words = similar(text, body)
        if words <= 0.1:
            continue
        score = words * 0.6 + sum(a * b for a, b in zip(page, embedding(body), strict=True)) * 0.4
        if not best or score > best[0]:
            best = (score, r.id)
    return best[1] if best else None


def sync_confluence(s, m):
    source = page_source("Mock", PAGE)
    docs = s.scalars(
        pages(s, m).where(Document.source == source).order_by(Document.created_at.desc())
    ).all()
    latest = docs[0] if docs else None
    current = (latest.metadata_json or {}).get("revision", 0) if latest else 0
    check(not (latest and latest.active and current >= 2), NOTHING, 409)
    version = 2 if latest else 1
    text = page_text(version)
    meta = {"page": PAGE, "revision": version, "related": related(s, m, PAGE_TITLE + " " + text)}
    if version >= 2:
        meta.update(
            change="代理權限有效期由三天改為七天，請檢查相關需求與驗收條件。",
            change_en="Delegated access changes from 3 to 7 days. Review related requirements "
            "and acceptance criteria.",
        )
    else:
        meta["summary_en"] = (
            "Delegated managers may download their department's reports for 3 days. "
            "Expiry and role must be verified."
        )
    # 團隊共用同一份頁面，只保留最新一版為有效文件。
    for old in docs:
        if old.active and old.owner_id != m.user_id:
            old.active = False
    doc = index_document(s, m, PAGE_TITLE, text, "Confluence", source, "team", "Mock", meta)
    log(s, m, "wiki-import", document=doc.id, revision=version)
    s.commit()
    return pick(s, m, "confluence", f"confluence:{doc.id}")


def latest_issue(s, m):
    return s.scalar(
        select(Issue.id)
        .join(
            Version,
            (Version.id == Issue.version_id) & (Version.organization_id == Issue.organization_id),
        )
        .where(
            Issue.organization_id == m.organization_id,
            Issue.mode == "Mock",
            Issue.status == "Jira Created",
            Issue.key.is_not(None),
        )
        .order_by(Issue.created_at.desc(), Issue.id)
        .limit(1)
    )


def sync_jira(s, m):
    iid = latest_issue(s, m)
    if not iid:
        load_scenario("uat", s, m)
        iid = latest_issue(s, m)
    check(iid, "Create a Jira issue first", 409)
    org = s.get(Org, m.organization_id)
    row = lock_linked(s, Issue.organization_id == org.id, Issue.id == iid)
    check(row, "Not found", 404)
    i, v, d = row
    if unavailable(s, i, d):
        raise HTTPException(429, "Wait for Jira retry window")
    r = s.scalar(scoped(Requirement, m).where(Requirement.id == v.requirement_id))
    entries = driven(s, m).get(i.id, [])
    done = entries[-1].details.get("scenario") if entries else None
    step = CYCLE[(CYCLE.index(done) + 1) % len(CYCLE)] if done in CYCLE else CYCLE[0]
    before = None if entries else capture(d)
    d = apply_read(s, org, i, v, d, "manual", m.user_id, step)
    run = s.scalar(scoped(SyncRun, m).where(SyncRun.issue_id == i.id, SyncRun.ordinal == d.run_number))
    details = {"system": "jira", "issue": i.id, "scenario": step, "run": run.id}
    if not entries:
        # 故事開始前的工單快照，供重設時還原。
        details["before"] = before
    log(s, m, "integration-sync", r, **details)
    s.commit()
    return pick(s, m, "jira", f"jira:{run.id}")


def candidates(s, m):
    """依時間由新到舊，列出已建立內建 Jira 工單的需求；未啟用 Jira 的工作區改用已核准的需求。"""
    oid = m.organization_id
    if s.get(Org, oid).jira_enabled:
        query = (
            select(Requirement, Version)
            .join(Version, (Version.requirement_id == Requirement.id) & (Version.organization_id == oid))
            .join(Issue, (Issue.version_id == Version.id) & (Issue.organization_id == oid))
            .where(
                Requirement.organization_id == oid,
                Issue.mode == "Mock",
                Issue.status == "Jira Created",
                Issue.key.is_not(None),
            )
            .order_by(Issue.created_at.desc(), Issue.id)
        )
    else:
        query = (
            select(Requirement, Version)
            .join(
                Version,
                (Version.requirement_id == Requirement.id)
                & (Version.number == Requirement.version)
                & (Version.organization_id == oid),
            )
            .where(Requirement.organization_id == oid, Requirement.status == "Approved")
            .order_by(Requirement.created_at.desc(), Requirement.id)
        )
    rows = s.execute(query).all()
    seen = set()
    for r, v in rows:
        if r.id not in seen:
            seen.add(r.id)
            yield r, v


def repository_for(s, m, r):
    code = s.scalar(
        scoped(Scenario, m).with_only_columns(Scenario.code).where(Scenario.requirement_id == r.id)
    )
    code = code.split("-", 1)[0] if code else None
    named = scoped(Repo, m).where(Repo.name == repository(code, r), Repo.mode == "Mock")
    linked = (
        scoped(Repo, m)
        .join(Link, (Link.repo_id == Repo.id) & (Link.organization_id == m.organization_id))
        .join(Version, (Version.id == Link.version_id) & (Version.organization_id == m.organization_id))
        .where(Version.requirement_id == r.id, Repo.mode == "Mock", Repo.scope == "managed")
        .order_by(Repo.created_at.desc())
    )
    return code, s.scalar(named) or s.scalar(linked)


def newest_run(repo):
    run = max(repo.data.get("runs", []), key=lambda x: (x.get("id") or 0, x.get("attempt") or 0))
    return f"github:{repo.id}:run:{run.get('id')}:{run.get('attempt') or 1}"


def sync_github(s, m):
    for r, v in candidates(s, m):
        code, repo = repository_for(s, m, r)
        if repo and not repo.enabled:
            continue
        if not repo:
            repo = provision(s, m, r, v, code, "manual")
            log(s, m, "repo-connect", r, repo=repo.id)
            s.commit()
            return pick(s, m, "github", newest_run(repo))
        if failing(repo):
            repo = s.scalar(scoped(Repo, m).where(Repo.id == repo.id).with_for_update())
            if not update(s, repo, "manual", "fixed"):
                raise HTTPException(429, "Retry later")
            log(s, m, "repo-sync", r, repo=repo.id)
            s.commit()
            return pick(s, m, "github", newest_run(repo))
    check(not any(True for _ in candidates(s, m)), NOTHING, 409)
    # 未啟用 Jira 時只追蹤已核准的需求，沒有可追蹤的需求即表示沒有新動態。
    check(s.get(Org, m.organization_id).jira_enabled, NOTHING, 409)
    rid = load_scenario("failure", s, m)["id"]
    r = s.scalar(scoped(Requirement, m).where(Requirement.id == rid))
    _, repo = repository_for(s, m, r)
    check(repo, NOTHING, 409)
    return pick(s, m, "github", newest_run(repo))


RUNNERS = {
    "salesforce": sync_salesforce,
    "confluence": sync_confluence,
    "jira": sync_jira,
    "github": sync_github,
}
# 上次重設後已有這些同步紀錄，就不再自動同步。
STARTED = (
    "integration-init",
    "integration-sync",
    "crm-sync",
    "wiki-import",
    "repo-connect",
    "repo-sync",
)


def starter(s, m):
    """首次同步以 PM 或管理員的身分建立資料，查看者先開啟時也不會成為需求負責人。"""
    if m.role in ("PM", "Admin"):
        return m
    return s.scalar(
        select(Member)
        .where(Member.organization_id == m.organization_id, Member.role.in_(("PM", "Admin")))
        .order_by(Member.created_at, Member.id)
        .limit(1)
    )


def autostart(s, m):
    """內建連線的工作區第一次開啟（或重設後再開啟）時，四個系統各自動同步一次，外部動態不會一片空白。"""
    if not builtin(s, m):
        return

    def started():
        query = scoped(Audit, m).with_only_columns(Audit.id).where(Audit.action.in_(STARTED))
        cutoff = reset_at(s, m)
        if cutoff:
            query = query.where(Audit.created_at > cutoff)
        return s.scalar(query.limit(1))

    if started():
        return
    s.scalar(select(Org).where(Org.id == m.organization_id).with_for_update())
    actor = starter(s, m)
    if started() or not actor:
        s.rollback()
        return
    # 先寫入紀錄再同步，同時開啟的其他請求就不會重複執行。
    log(s, actor, "integration-init")
    s.commit()
    for system in SYSTEMS:
        if not connected(s, actor, system):
            continue
        try:
            RUNNERS[system](s, actor)
        except HTTPException:
            s.rollback()


@router.post("/hub/{system}/sync")
def sync(system: str, s: DB, m: Editor):
    check(system in SYSTEMS, "Not found", 404)
    if not connected(s, m, system):
        jira_off = system == "jira" and switchable(m)
        raise HTTPException(
            409, "Turn on Jira in workspace settings first" if jira_off else "Integration not connected"
        )
    s.scalar(select(Org).where(Org.id == m.organization_id).with_for_update())
    return {"event": RUNNERS[system](s, m)}


def driven(s, m):
    """上次重設後由整合中心推進的工單紀錄，依工單分組並依時間排序。"""
    query = scoped(Audit, m).where(Audit.action == "integration-sync")
    cutoff = reset_at(s, m)
    if cutoff:
        query = query.where(Audit.created_at > cutoff)
    grouped = defaultdict(list)
    for x in s.scalars(query.order_by(Audit.created_at)):
        if x.details.get("system") == "jira":
            grouped[x.details.get("issue")].append(x)
    return grouped


def capture(d):
    if not d:
        return None
    values = {k: getattr(d, k) for k in SNAPSHOT}
    return {k: v.isoformat() if isinstance(v, date) else v for k, v in values.items()}


def restore(d, snapshot):
    for key, value in snapshot.items():
        if value and key == "due_date":
            value = date.fromisoformat(value)
        elif value and key.endswith(("_at", "_after")):
            value = datetime.fromisoformat(value)
        setattr(d, key, value)


def initial(s, m, issue, d):
    """較早的紀錄沒有快照時，改用內建工單建立時的狀態。"""
    v = s.scalar(scoped(Version, m).where(Version.id == issue.version_id))
    code = s.scalar(
        scoped(Scenario, m)
        .with_only_columns(Scenario.code)
        .where(Scenario.requirement_id == v.requirement_id)
    )
    data = read_mock(issue, v, d, "done" if code and code.split("-")[0] == "uat" else "normal")
    restore(d, {k: x.isoformat() if isinstance(x, date) else x for k, x in data.items()})
    d.stage = stage_for(d.status, d.category_key)
    d.sync_state, d.failures, d.error_code, d.retry_after = "ok", 0, None, None


def reset_jira(s, m):
    """移除整合中心產生的同步紀錄與狀態歷程，並把工單還原為故事開始前的快照。"""
    oid = m.organization_id
    removed = 0
    for iid, entries in driven(s, m).items():
        issue = s.scalar(scoped(Issue, m).where(Issue.id == iid).with_for_update())
        if not issue:
            continue
        runs = {x.details["run"] for x in entries if x.details.get("run")}
        for x in entries:
            if not x.details.get("run"):
                # 較早的紀錄未保存同步編號，改以同一操作者與時間比對。
                window = (x.created_at - timedelta(seconds=5), x.created_at + timedelta(seconds=5))
                runs.update(
                    s.scalars(
                        scoped(SyncRun, m)
                        .with_only_columns(SyncRun.id)
                        .where(
                            SyncRun.issue_id == iid,
                            SyncRun.trigger == "manual",
                            SyncRun.actor_id == x.user_id,
                            SyncRun.created_at.between(*window),
                        )
                    )
                )
        if runs:
            s.execute(
                delete(StatusHistory).where(
                    StatusHistory.organization_id == oid, StatusHistory.run_id.in_(runs)
                )
            )
            removed += s.execute(
                delete(SyncRun).where(
                    SyncRun.organization_id == oid, SyncRun.issue_id == iid, SyncRun.id.in_(runs)
                )
            ).rowcount
        d = s.scalar(scoped(Delivery, m).where(Delivery.issue_id == iid))
        if not d:
            continue
        first = entries[0].details
        if first.get("before"):
            restore(d, first["before"])
        elif "before" not in first:
            initial(s, m, issue, d)
        d.run_number = (
            s.scalar(
                scoped(SyncRun, m)
                .with_only_columns(func.max(SyncRun.ordinal))
                .where(SyncRun.issue_id == iid)
            )
            or 0
        )
    return removed


def reset_salesforce(s, m):
    rows = s.scalars(
        scoped(Source, m).where(Source.provider == "Salesforce", Source.mode == "Mock")
    ).all()
    for x in rows:
        s.delete(x)
    return len(rows)


def reset_confluence(s, m):
    oid = m.organization_id
    ids = list(
        s.scalars(
            scoped(Document, m)
            .with_only_columns(Document.id)
            .where(Document.kind == "Confluence", Document.mode == "Mock")
        )
    )
    if ids:
        s.execute(delete(Chunk).where(Chunk.organization_id == oid, Chunk.document_id.in_(ids)))
        s.execute(delete(Document).where(Document.organization_id == oid, Document.id.in_(ids)))
    return len(ids)


def reset_github(s, m):
    oid = m.organization_id
    removed = 0
    for repo in s.scalars(scoped(Repo, m).where(Repo.mode == "Mock").with_for_update()).all():
        if not PROVISIONED.fullmatch(repo.name):
            continue
        # 已匯入測試報告的儲存庫保留，不移除使用者建立的測試證據。
        if s.scalar(scoped(Report, m).with_only_columns(Report.id).where(Report.repo_id == repo.id)):
            continue
        s.execute(delete(Link).where(Link.organization_id == oid, Link.repo_id == repo.id))
        s.execute(delete(RepoSync).where(RepoSync.organization_id == oid, RepoSync.repo_id == repo.id))
        s.delete(repo)
        removed += 1
    return removed


@router.post("/hub/reset")
def reset(s: DB, m: Admin):
    """移除內建連線產生的資料，讓下一次同步從第一步開始；使用者建立的需求保留。"""
    check(builtin(s, m), "Integration not connected", 409)
    s.scalar(select(Org).where(Org.id == m.organization_id).with_for_update())
    removed = {
        "salesforce": reset_salesforce(s, m),
        "confluence": reset_confluence(s, m),
        "jira": reset_jira(s, m),
        "github": reset_github(s, m),
    }
    log(s, m, "integration-reset", removed=removed)
    s.commit()
    return {"reset": True, "removed": removed}
