from datetime import timedelta
from hashlib import sha256
from secrets import token_urlsafe
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .db import DEMO, Audit, Member, Org, Token, User, env, now, session

router = APIRouter()
DB = Annotated[Session, Depends(session)]
Role = Literal["Admin", "PM", "Engineer", "Viewer"]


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


def auth(
    s: DB,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))],
):
    check(credentials, "Login required", 401)
    token = digest(credentials.credentials)
    m = s.scalar(select(Member).where(Member.token_hash == token))
    if m and s.get(Org, m.organization_id).slug.startswith("work-"):
        check(False, "Activate invitation first", 401)
    if not m:
        m = s.scalar(
            select(Member)
            .join(Token)
            .where(
                Token.digest == token,
                Token.expires > now(),
                Token.organization_id == Member.organization_id,
            )
        )
    check(m and (DEMO or not m.demo), "Session expired", 401)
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
    o = s.get(Org, m.organization_id)
    u = s.get(User, m.user_id)
    return {
        "id": m.id,
        "role": m.role,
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
    rows = s.scalars(select(Member).where(Member.demo.is_(True)).order_by(Member.created_at))
    return [profile(s, m) for m in rows]


class Login(BaseModel):
    id: UUID


@router.post("/demo-login")
def login(body: Login, s: DB):
    check(DEMO)
    m = s.get(Member, str(body.id))
    check(m and m.demo, "Account unavailable", 401)
    return start_session(s, m, "demo-login")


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


@router.get("/members")
def members(s: DB, m: Admin):
    return [
        profile(s, x)
        for x in s.scalars(select(Member).where(Member.organization_id == m.organization_id))
    ]


class Change(BaseModel):
    role: Role


class Invite(Change):
    name: str = Field(min_length=1, max_length=80, pattern=r"\S")
    email: str = Field(pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$", max_length=200)


@router.post("/members")
def invite(body: Invite, s: DB, m: Admin):
    email = body.email.lower()
    check(not s.scalar(select(User).where(User.email == email)), "Account unavailable", 409)
    user = User(name=body.name, email=email)
    s.add(user)
    s.flush()
    token = token_urlsafe(36)
    s.add(
        Member(
            organization_id=m.organization_id, user_id=user.id, role=body.role, token_hash=digest(token)
        )
    )
    log(s, m, "invite", member=user.id, role=body.role)
    s.commit()
    return {"token": token}


@router.patch("/members/{mid}")
def role(mid: UUID, body: Change, s: DB, m: Admin):
    member = s.get(Member, str(mid))
    check(member and member.organization_id == m.organization_id, "Not found", 404)
    check(member.id != m.id, "Cannot change own role", 409)
    member.role = body.role
    log(s, m, "role", member=str(mid), role=body.role)
    s.commit()
    return profile(s, member)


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
