import time
from datetime import UTC, timedelta
from hashlib import sha256
from secrets import token_urlsafe
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .db import DEMO, Audit, Member, Org, Token, User, env, now, session
from .emails import EmailAddress

router = APIRouter()
DB = Annotated[Session, Depends(session)]
Role = Literal["Admin", "PM", "Engineer", "Viewer"]
ROLES = ("Admin", "PM", "Engineer", "Viewer")
ROOT_EMAIL = "admin@primary.example"
INVITATION_SECONDS = 72 * 3600
# 停用的成員保留歷程。角色欄位改為 Viewer，任何寫入、管理或指派檢查都不會通過；
# 原角色只寫在已撤銷的邀請欄位供名單顯示，前綴不可能與 SHA-256 雜湊相同。
DISABLED = "disabled:"


def digest(token):
    return sha256(token.encode()).hexdigest()


def check(condition, message="Forbidden", code=403):
    if not condition:
        raise HTTPException(code, message)


def log(s, m, action, r=None, **data):
    s.add(
        Audit(
            organization_id=m.organization_id,
            user_id=m.user_id,
            action=action,
            requirement_id=r.id if r else None,
            details=data,
        )
    )


def disabled(m):
    return bool(m.token_hash) and m.token_hash.startswith(DISABLED)


def role_of(m):
    """名單顯示原角色；權限判斷一律使用欄位中的角色。"""
    if disabled(m):
        previous = m.token_hash.split(":")[1]
        return previous if previous in ROLES else "Viewer"
    return m.role


def is_root(s, m):
    return s.get(Org, m.organization_id).slug == "primary" and s.get(User, m.user_id).email == ROOT_EMAIL


def pending(s, m):
    return bool(m.token_hash) and not disabled(m) and not is_root(s, m)


def invitation_code():
    # 簽發時間附在代碼末端並一起雜湊，無法竄改延長期限，也不需要新增欄位。
    return f"{token_urlsafe(36)}.{int(time.time())}"


def invitation_current(m, code):
    stamp = code.rpartition(".")[2]
    if "." in code and stamp.isascii() and stamp.isdigit():
        issued = int(stamp)
    else:
        # 舊格式邀請沒有時間，以建立成員的時間計算。
        issued = m.created_at.replace(tzinfo=UTC).timestamp()
    return time.time() - issued <= INVITATION_SECONDS


def auth(
    s: DB,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))],
):
    check(credentials, "Login required", 401)
    # 只接受 12 小時工作階段。管理員金鑰與邀請碼須先換發，不能直接當作持有憑證。
    m = s.scalar(
        select(Member)
        .join(Token, Token.member_id == Member.id)
        .where(
            Token.digest == digest(credentials.credentials),
            Token.expires > now(),
            Token.organization_id == Member.organization_id,
        )
    )
    check(m and (DEMO or not m.demo) and not disabled(m), "Session expired", 401)
    from . import delivery_bridge

    if not m.demo and DEMO and env("APP_ENV") == "private_demo":
        check(delivery_bridge.owner(s.get(Org, m.organization_id).slug, m), "Session expired", 401)
    return m


Actor = Annotated[Member, Depends(auth)]


def writer(m: Actor):
    check(m.role in ("PM", "Admin"))
    return m


Editor = Annotated[Member, Depends(writer)]


def admin(m: Actor):
    check(m.role == "Admin")
    return m


Admin = Annotated[Member, Depends(admin)]


SAMPLE_ORGS = {"a": "Northline Systems", "b": "Ternion Digital"}


def sample_name(org):
    if org.slug in SAMPLE_ORGS and org.name == "Demo Company " + org.slug.upper():
        return SAMPLE_ORGS[org.slug]
    return org.name


def profile(s, m):
    return member_profile(m, s.get(Org, m.organization_id), s.get(User, m.user_id))


def member_profile(m, o, u):
    return {
        "id": m.id,
        "role": role_of(m),
        "name": u.name,
        "org": sample_name(o) if m.demo else o.name,
        "slug": o.slug,
        "demo": DEMO and m.demo and o.slug in ("a", "b", "workday"),
        "jira_enabled": o.jira_enabled,
    }


@router.get("/accounts")
def accounts(s: DB):
    if not DEMO:
        return []
    rows = s.execute(
        select(Member, Org, User)
        .select_from(Member)
        .join(Org, Member.organization_id == Org.id)
        .join(User, Member.user_id == User.id)
        .where(Member.demo.is_(True))
        .order_by(Member.created_at)
    )
    result = [member_profile(m, o, u) for m, o, u in rows if not disabled(m)]
    from . import delivery_bridge

    if delivery_bridge.enabled() and env("OWNER_SECRET_ARN") and env("SITE_ENABLED") == "true":
        owner = s.get(Member, env("CONFLUENCE_MEMBER_ID"))
        if (
            owner
            and not disabled(owner)
            and delivery_bridge.owner(s.get(Org, owner.organization_id).slug, owner)
        ):
            result.insert(0, profile(s, owner))
    return result


class Login(BaseModel):
    id: UUID


@router.post("/demo-login")
def login(body: Login, s: DB):
    check(DEMO)
    m = s.get(Member, str(body.id))
    check(m and m.demo and not disabled(m), "Account unavailable", 401)
    from .rc.calendar import refresh
    from .requests import me

    refresh(s, m)
    return {**start_session(s, m, "demo-login"), "profile": me(s, m)}


@router.post("/delivery-login")
def delivery_login(request: Request, s: DB):
    from . import delivery_bridge

    check(
        DEMO
        and delivery_bridge.enabled()
        and request.scope.get("aws.event", {}).get("verifiedOwner") is True
    )
    m = s.get(Member, env("CONFLUENCE_MEMBER_ID"))
    check(m and not disabled(m) and delivery_bridge.owner(s.get(Org, m.organization_id).slug, m))
    from .requests import me

    return {**start_session(s, m, "owner-workspace-login"), "profile": me(s, m)}


def start_session(s, m, event):
    token = token_urlsafe(36)
    s.execute(delete(Token).where(Token.expires < now()))
    s.add(
        Token(
            organization_id=m.organization_id,
            member_id=m.id,
            digest=digest(token),
            expires=now() + timedelta(hours=12),
        )
    )
    log(s, m, event)
    s.commit()
    return {"token": token}


@router.post("/logout")
def logout(s: DB, m: Actor, c: Annotated[HTTPAuthorizationCredentials, Depends(HTTPBearer())]):
    s.execute(delete(Token).where(Token.member_id == m.id, Token.digest == digest(c.credentials)))
    s.commit()
    return {"ok": True}


def member_item(s, m):
    return {**profile(s, m), "disabled": disabled(m), "pending": pending(s, m)}


@router.get("/members")
def members(s: DB, m: Admin):
    return [
        member_item(s, x)
        for x in s.scalars(select(Member).where(Member.organization_id == m.organization_id))
    ]


class Change(BaseModel):
    role: Role


class Invite(Change):
    name: str = Field(min_length=1, max_length=80, pattern=r"\S")
    email: EmailAddress


@router.post("/members")
def invite(body: Invite, s: DB, m: Admin):
    email = body.email
    check(not s.scalar(select(User).where(User.email == email)), "Account unavailable", 409)
    user = User(name=body.name, email=email)
    s.add(user)
    s.flush()
    token = invitation_code()
    s.add(
        Member(
            organization_id=m.organization_id, user_id=user.id, role=body.role, token_hash=digest(token)
        )
    )
    log(s, m, "invite", member=user.id, role=body.role)
    s.commit()
    return {"token": token}


def revoke_sessions(s, m):
    s.execute(delete(Token).where(Token.member_id == m.id))


def managed(s, m, mid):
    member = s.scalar(select(Member).where(Member.id == str(mid)).with_for_update())
    check(member and member.organization_id == m.organization_id, "Not found", 404)
    return member


@router.patch("/members/{mid}")
def role(mid: UUID, body: Change, s: DB, m: Admin):
    member = managed(s, m, mid)
    check(member.id != m.id, "Cannot change own role", 409)
    check(not disabled(member), "Member disabled", 409)
    member.role = body.role
    log(s, m, "role", member=str(mid), role=body.role)
    s.commit()
    return member_item(s, member)


@router.post("/members/{mid}/invite")
def reissue(mid: UUID, s: DB, m: Admin):
    member = managed(s, m, mid)
    check(pending(s, member), "Invitation unavailable", 409)
    token = invitation_code()
    member.token_hash = digest(token)
    # 尚未啟用的成員只能以邀請碼換發工作階段，換新代碼時一併撤銷舊代碼換得的登入。
    revoke_sessions(s, member)
    log(s, m, "invite-reissued", member=member.id)
    s.commit()
    return {"token": token}


@router.delete("/members/{mid}")
def disable(mid: UUID, s: DB, m: Admin):
    from .rc.models import LocalAccount

    member = managed(s, m, mid)
    check(member.id != m.id, "Cannot disable yourself", 409)
    check(not is_root(s, member), "Cannot disable the workspace owner", 409)
    if not disabled(member):
        previous = member.role
        member.token_hash = f"{DISABLED}{previous}:{member.id}"
        member.role = "Viewer"
        revoke_sessions(s, member)
        s.execute(delete(LocalAccount).where(LocalAccount.member_id == member.id))
        log(s, m, "member-disabled", member=member.id, role=previous)
        s.commit()
    return member_item(s, member)


class OrgInput(BaseModel):
    name: str = Field(min_length=1, max_length=80, pattern=r"\S")
    jira_enabled: bool


@router.patch("/organization")
def settings(body: OrgInput, s: DB, m: Admin):
    org = s.get(Org, m.organization_id)
    org.name = body.name.strip()
    org.jira_enabled = body.jira_enabled
    log(s, m, "settings", **body.model_dump())
    s.commit()
    return profile(s, m)


def bootstrap(s):
    if DEMO:
        for slug in ["a", "b"]:
            if s.scalar(select(Org).where(Org.slug == slug)):
                continue
            org = Org(name=SAMPLE_ORGS[slug], slug=slug)
            s.add(org)
            s.flush()
            for name, role_name in zip(
                ["Alex Chen", "Olivia Lin", "Marcus Lee", "Sophia Wu"],
                ["PM", "Admin", "Engineer", "Viewer"],
            ):
                u = User(name=name, email=f"{role_name.lower()}@{slug}.example")
                s.add(u)
                s.flush()
                s.add(Member(organization_id=org.id, user_id=u.id, demo=True, role=role_name))
    elif env("ADMIN_TOKEN"):
        check(len(env("ADMIN_TOKEN")) >= 32, "ADMIN_TOKEN too short", 422)
        org = s.scalar(select(Org).where(Org.slug == "primary"))
        if not org:
            org = Org(name=env("ORG_NAME", "Primary"), slug="primary")
            u = User(name="Administrator", email="admin@primary.example")
            s.add_all([org, u])
            s.flush()
            s.add(
                Member(
                    organization_id=org.id,
                    user_id=u.id,
                    role="Admin",
                    token_hash=digest(env("ADMIN_TOKEN")),
                )
            )
        else:
            root = s.scalar(
                select(Member)
                .join(User)
                .where(Member.organization_id == org.id, User.email == "admin@primary.example")
            )
            root.token_hash = digest(env("ADMIN_TOKEN"))
    s.commit()
