"""工作區的帳號、任務及變更歷程。示範登入與本機註冊分開。"""

from datetime import date
from typing import Literal
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import select

from ..auth import (
    DB,
    Actor,
    Editor,
    check,
    digest,
    disabled,
    invitation_current,
    is_root,
    log,
    revoke_sessions,
    start_session,
)
from ..db import DEMO, Member, Org, Project, Requirement, User, env, now, uuid
from ..jira_read import today
from ..requests import find, scoped
from .common import Body, Text, add, get, public
from .models import Dependency, LocalAccount, Task, TaskEvent

router = APIRouter()
passwords = PasswordHasher()
dummy = passwords.hash(uuid())


def signup_allowed():
    return (
        env("APP_ENV", "development") == "development" and env("LOCAL_SIGNUP", "true").lower() == "true"
    )


def single_user_preview():
    return (
        env("APP_ENV", "development") == "development"
        and env("LOCAL_SINGLE_USER", "false").lower() == "true"
        and env("LOCAL_PREVIEW_DATA", "false").lower() == "true"
    )


@router.get("/access")
def options(s: DB):
    result = {
        "signup": signup_allowed() and not single_user_preview(),
        "auto_demo": DEMO and env("DEMO_AUTO_LOGIN", "false").lower() == "true",
    }
    if single_user_preview():
        result.update(
            single_user=True,
            workspace_exists=bool(s.scalar(select(Member.id).where(Member.demo.is_(False)))),
        )
    return result


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$", max_length=200)
    password: SecretStr = Field(min_length=12, max_length=128)


class Signup(Credentials):
    name: Text
    organization: Text


@router.post("/access/create")
def create_workspace(body: Signup, s: DB):
    check(signup_allowed(), "Signup disabled")
    email = body.email.casefold()
    check(not s.scalar(select(User.id).where(User.email == email)), "Account unavailable", 409)
    password_hash = passwords.hash(body.password.get_secret_value())
    org = Org(slug="work-" + uuid(), name=body.organization, jira_enabled=False)
    user = User(name=body.name, email=email)
    s.add_all([org, user])
    s.flush()
    m = Member(organization_id=org.id, user_id=user.id, role="Admin", demo=False)
    s.add(m)
    s.flush()
    add(s, m, LocalAccount, member_id=m.id, password_hash=password_hash)
    return start_session(s, m, "workspace-created")


class Activate(Credentials):
    invitation: SecretStr = Field(min_length=32, max_length=200)


@router.post("/access/activate")
def activate(body: Activate, s: DB):
    m = s.scalar(
        select(Member)
        .join(User)
        .join(Org, Org.id == Member.organization_id)
        .where(
            Member.demo.is_(False),
            (
                Org.slug.startswith("work-")
                | ((Org.slug == "primary") & (User.email != "admin@primary.example"))
            ),
            User.email == body.email.casefold(),
            Member.token_hash == digest(body.invitation.get_secret_value()),
        )
        .with_for_update(of=Member)
    )
    check(m, "Invalid invitation", 403)
    check(invitation_current(m, body.invitation.get_secret_value()), "Invitation expired", 403)
    add(
        s,
        m,
        LocalAccount,
        member_id=m.id,
        password_hash=passwords.hash(body.password.get_secret_value()),
    )
    m.token_hash = None
    # 啟用前以邀請碼換得的工作階段一律失效，只保留設定密碼後的新登入。
    revoke_sessions(s, m)
    return start_session(s, m, "invitation-activated")


class AccessToken(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: SecretStr = Field(max_length=512)


@router.post("/access/token")
def token_login(body: AccessToken, s: DB):
    """管理員金鑰或邀請碼換發 12 小時工作階段，原值不能直接呼叫 API。"""
    code = body.token.get_secret_value()
    m = s.scalar(select(Member).where(Member.token_hash == digest(code))) if len(code) >= 32 else None
    check(m and not m.demo, "Invalid access token", 401)
    if not is_root(s, m):
        # 自建工作區的邀請須設定密碼啟用，不提供金鑰登入。
        check(not s.get(Org, m.organization_id).slug.startswith("work-"), "Invalid access token", 401)
        check(invitation_current(m, code), "Invitation expired", 403)
    return start_session(s, m, "token-login")


@router.post("/access/sign-in")
def password_login(body: Credentials, s: DB):
    entry = s.execute(
        select(Member, LocalAccount)
        .join(User, Member.user_id == User.id)
        .join(
            LocalAccount,
            (LocalAccount.member_id == Member.id)
            & (LocalAccount.organization_id == Member.organization_id),
        )
        .where(User.email == body.email.casefold(), Member.demo.is_(False))
    ).first()
    if not entry and single_user_preview():
        check(
            not s.scalar(select(Member.id).where(Member.demo.is_(False))),
            "Invalid sign-in",
            401,
        )
        org = Org(
            slug="workspace",
            name=env("LOCAL_ORG_NAME", "Northstar Commerce"),
            jira_enabled=False,
        )
        user = User(name=env("LOCAL_OWNER_NAME", "Program Owner"), email=body.email.casefold())
        s.add_all([org, user])
        s.flush()
        m = Member(organization_id=org.id, user_id=user.id, role="Admin", demo=False)
        s.add(m)
        s.flush()
        add(
            s,
            m,
            LocalAccount,
            member_id=m.id,
            password_hash=passwords.hash(body.password.get_secret_value()),
        )
        from .workday import create_samples

        create_samples(s, local=True, org=org)
        return start_session(s, m, "workspace-initialized")
    try:
        passwords.verify(entry[1].password_hash if entry else dummy, body.password.get_secret_value())
    except VerificationError:
        check(False, "Invalid sign-in", 401)
    check(entry and not disabled(entry[0]), "Invalid sign-in", 401)
    m, account = entry
    if passwords.check_needs_rehash(account.password_hash):
        account.password_hash = passwords.hash(body.password.get_secret_value())
    return start_session(s, m, "workspace-login")


State = Literal["todo", "doing", "blocked", "done"]
Priority = Literal["normal", "high", "urgent"]


class NewTask(Body):
    project_id: UUID | None = None
    title: Text
    detail: str = Field(default="", max_length=5000)
    requirement_id: UUID | None = None
    assignee_id: UUID
    due: date | None = None
    forecast_due: date | None = None
    remaining_days: int | None = Field(default=None, ge=0, le=3650, strict=True)
    priority: Priority = "normal"


class Update(Body):
    revision: int = Field(ge=1)
    title: Text | None = None
    detail: str | None = Field(default=None, max_length=5000)
    status: State | None = None
    assignee_id: UUID | None = None
    due: date | None = None
    forecast_due: date | None = None
    remaining_days: int | None = Field(default=None, ge=0, le=3650, strict=True)
    priority: Priority | None = None
    comment: str = Field(default="", max_length=3000)


def check_assignee(s, m, ident):
    member = get(s, m, Member, ident)
    check(member.role != "Viewer", "Choose an active contributor", 422)
    return member.id


def record(s, m, task, changes, comment):
    s.flush()
    add(
        s,
        m,
        TaskEvent,
        author_id=m.id,
        task_id=task.id,
        changes=changes,
        comment=comment,
        revision=task.revision,
    )
    r = find(s, m, task.requirement_id) if task.requirement_id else None
    log(
        s,
        m,
        "task-updated" if task.revision > 1 else "task-created",
        r,
        task=task.id,
        fields=list(changes),
    )
    return {"id": task.id, "revision": task.revision}


@router.post("/tasks")
def create_task(body: NewTask, s: DB, m: Editor):
    result = stage_task(body, s, m)
    s.commit()
    return result


def stage_task(body: NewTask, s, m):
    """任務、歷程與來源連結由呼叫者在同一筆交易提交。"""
    s.scalar(select(Org).where(Org.id == m.organization_id).with_for_update())
    owner = check_assignee(s, m, body.assignee_id)
    rid = find(s, m, body.requirement_id).id if body.requirement_id else None
    project = get(s, m, Project, body.project_id) if body.project_id else None
    if rid and project:
        check(find(s, m, rid).project_id == project.id, "Project mismatch", 422)
    task = add(
        s,
        m,
        Task,
        title=body.title,
        detail=body.detail,
        creator_id=m.id,
        assignee_id=owner,
        project_id=project.id if project and not rid else None,
        requirement_id=rid,
        priority=body.priority,
        due=body.due,
        forecast_due=body.forecast_due,
        remaining_days=body.remaining_days,
    )
    return record(
        s,
        m,
        task,
        {
            "status": [None, "todo"],
            "assignee_id": [None, owner],
            "due": [None, str(body.due) if body.due else None],
            "forecast_due": [None, str(body.forecast_due) if body.forecast_due else None],
            "remaining_days": [None, body.remaining_days],
        },
        "",
    )


@router.patch("/tasks/{tid}")
def change_task(tid: UUID, body: Update, s: DB, m: Actor):
    s.scalar(select(Org).where(Org.id == m.organization_id).with_for_update())
    task = get(s, m, Task, tid, True)
    if body.status == "done":
        unmet = s.scalar(
            scoped(Dependency, m)
            .join(Task, Task.id == Dependency.required_id)
            .where(
                Dependency.task_id == task.id,
                Task.organization_id == m.organization_id,
                Task.status != "done",
            )
        )
        check(not unmet, "Unfinished prerequisites", 409)
    elif body.status and task.status == "done":
        check(
            not s.scalar(
                scoped(Dependency, m)
                .join(Task, Task.id == Dependency.task_id)
                .where(
                    Dependency.required_id == task.id,
                    Task.organization_id == m.organization_id,
                    Task.status == "done",
                )
            ),
            "Reopen dependent work first",
            409,
        )
    manager = m.role in ("Admin", "PM")
    check(manager or (m.role == "Engineer" and m.id == task.assignee_id))
    check(task.revision == body.revision, "Conflict. Please refresh.", 409)
    data = body.model_dump(exclude_unset=True, exclude={"revision", "comment"})
    check(manager or set(data) <= {"status"})
    check(
        all(
            value is not None or k in {"due", "forecast_due", "remaining_days"}
            for k, value in data.items()
        ),
        "Invalid task",
        422,
    )
    if "assignee_id" in data:
        data["assignee_id"] = check_assignee(s, m, data["assignee_id"])
    changes = {}
    for k, v in data.items():
        old = getattr(task, k)
        if old != v:
            changes[k] = [str(old) if old is not None else None, str(v) if v is not None else None]
            setattr(task, k, v)
    check(changes or body.comment, "No changes", 422)
    if "status" in changes and task.status == "blocked":
        check(body.comment, "Describe the blocker", 422)
    task.updated_at = now()
    result = record(s, m, task, changes, body.comment)
    s.commit()
    return result


@router.get("/tasks/{tid}/history")
def history(tid: UUID, s: DB, m: Actor):
    task = get(s, m, Task, tid)
    events = s.scalars(
        scoped(TaskEvent, m).where(TaskEvent.task_id == task.id).order_by(TaskEvent.revision.desc())
    )
    return [public(x, "revision", "changes", "author_id", "comment") for x in events]


@router.get("/tasks")
def tasks(s: DB, m: Actor):
    day = today()
    members = [
        {
            "id": member.id,
            "name": name,
            "role": member.role,
            "disabled": disabled(member),
        }
        for member, name in s.execute(
            select(Member, User.name)
            .join(User, User.id == Member.user_id)
            .where(Member.organization_id == m.organization_id)
            .order_by(User.name)
        )
    ]
    projects = dict(
        s.execute(
            select(Project.id, Project.name).where(Project.organization_id == m.organization_id)
        ).all()
    )
    records = s.execute(
        select(Task, Requirement.number, Requirement.title, Requirement.project_id)
        .outerjoin(
            Requirement,
            (Requirement.id == Task.requirement_id) & (Requirement.organization_id == m.organization_id),
        )
        .where(Task.organization_id == m.organization_id)
        .order_by(Task.updated_at.desc())
    )
    items = []
    deps = {}
    for link in s.scalars(scoped(Dependency, m)):
        deps.setdefault(link.task_id, []).append(link.required_id)
    for x, n, title, pid in records:
        late = max(0, (day - x.due).days) if x.due and x.status != "done" else 0
        items.append(
            dict(
                **public(
                    x,
                    "assignee_id",
                    "creator_id",
                    "title",
                    "detail",
                    "due",
                    "forecast_due",
                    "remaining_days",
                    "priority",
                    "status",
                    "revision",
                    "requirement_id",
                    "updated_at",
                ),
                project_id=pid or x.project_id,
                project=projects.get(pid or x.project_id),
                requires=deps.get(x.id, []),
                number=n,
                requirement=title,
                overdue=late,
            )
        )
    active = [x for x in items if x["status"] != "done"]
    active_ids = {x["id"] for x in active}
    for x in items:
        x["waiting_for"] = (
            [key for key in x["requires"] if key in active_ids] if x["id"] in active_ids else []
        )
    return {
        "members": members,
        "projects": projects,
        "tasks": items,
        "today": day,
        "summary": {
            "active": len(active),
            "mine": sum(x["assignee_id"] == m.id for x in active),
            "overdue": sum(bool(x["overdue"]) for x in active),
            "blocked": sum(x["status"] == "blocked" for x in active),
            "done": len(items) - len(active),
        },
    }
