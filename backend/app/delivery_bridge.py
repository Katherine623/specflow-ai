"""東京私人站的外部服務連線。只有獨立交付工作區可使用。"""

import json
import os
import re

import httpx

SLUG = "delivery-lab"


def enabled():
    env = os.getenv
    return bool(
        env("APP_ENV") == "private_demo"
        and env("SPECFLOW_LAMBDA") == "1"
        and env("AWS_REGION") == "ap-northeast-1"
        and env("LIVE_ORG") == SLUG
        and env("JIRA_MODE") == "live"
        and env("JIRA_AUTH_MODE") == "oauth"
        and bool(env("CONFLUENCE_MEMBER_ID"))
        and re.fullmatch(
            r"arn:aws:lambda:ap-northeast-1:[0-9]{12}:function:specflow-showcase-delivery",
            env("DELIVERY_BRIDGE_ARN", ""),
        )
    )


def workspace(slug):
    return slug == SLUG and enabled()


def owner(slug, member):
    return (
        workspace(slug)
        and bool(member.id)
        and member.id == os.getenv("CONFLUENCE_MEMBER_ID")
        and member.role == "Admin"
        and not member.demo
    )


def provision(s):
    from uuid import UUID

    from sqlalchemy import select

    from .db import Member, Org, User

    if not enabled():
        raise ValueError("Disabled")
    mid = str(UUID(os.environ["CONFLUENCE_MEMBER_ID"]))
    org = s.scalar(select(Org).where(Org.slug == SLUG))
    if org:
        member = s.get(Member, mid)
        if not member or member.organization_id != org.id or not owner(org.slug, member):
            raise ValueError("Workspace mismatch")
        return
    org = Org(name="Delivery Lab", slug=SLUG)
    user = User(name="Workspace Owner", email="owner@delivery.invalid")
    s.add_all([org, user])
    s.flush()
    s.add(Member(id=mid, organization_id=org.id, user_id=user.id, role="Admin", demo=False))
    s.commit()


def invoke(provider, payload):
    if not enabled():
        raise httpx.RequestError("Delivery disabled")
    import boto3
    from botocore.config import Config

    try:
        client = boto3.client(
            "lambda",
            region_name="ap-northeast-1",
            config=Config(
                use_dualstack_endpoint=True,
                connect_timeout=3,
                read_timeout=50 if provider == "github" else 23,
                retries={"total_max_attempts": 1},
            ),
        )
        result = client.invoke(
            FunctionName=os.environ["DELIVERY_BRIDGE_ARN"],
            InvocationType="RequestResponse",
            Payload=json.dumps({"provider": provider, "input": payload}).encode(),
        )
        if result.get("FunctionError") or result["StatusCode"] != 200:
            raise ValueError
        data = json.load(result["Payload"])
        if not isinstance(data, dict) or data.get("error"):
            raise ValueError
        return data
    except Exception:  # noqa: BLE001 - 不回傳上游錯誤或憑證
        raise httpx.RequestError("Delivery unavailable") from None


def session(provider, base):
    class Relay(httpx.BaseTransport):
        def handle_request(self, request):
            request.read()
            return forward(request)

    def forward(request):
        if not str(request.url).startswith(base):
            raise httpx.RequestError("Unexpected destination")
        data = invoke(
            provider,
            {"method": request.method, "url": str(request.url), "body": request.content.decode()},
        )
        return httpx.Response(data["status"], json=data["data"], headers=data.get("headers", {}))

    return httpx.Client(base_url=base, transport=Relay(), trust_env=False, follow_redirects=False)


def verify_sources(s):
    from sqlalchemy import select

    from . import jira_client
    from .auth import disabled
    from .db import Member, Org
    from .rc import connectors, sources
    from .rc.models import Repo

    if not enabled():
        raise ValueError("Disabled")
    m = s.get(Member, os.environ["CONFLUENCE_MEMBER_ID"])
    if not m or disabled(m) or not owner(s.get(Org, m.organization_id).slug, m):
        raise ValueError("Owner unavailable")
    result = {}
    project = os.environ["JIRA_PROJECT_KEY"]
    with jira_client.client({"jira": "Live", "project_key": project}) as c:
        result["jira"] = c.get("project/" + project).raise_for_status().json()["key"] == project
    page = os.environ["DELIVERY_PAGE"]
    result["wiki_revision"] = sources.confluence(sources.Page(mode="Live", page=page), s, m)["revision"]
    if os.getenv("SALESFORCE_READ_ENABLED") == "true":
        result["cases"] = sources.sync_crm(s, m, "Live", True)["seen"]
    name = os.environ["GITHUB_REPOSITORIES"]

    def repo():
        return s.scalar(
            select(Repo).where(
                Repo.organization_id == m.organization_id, Repo.mode == "Live", Repo.name == name
            )
        )

    row = repo()
    if not row:
        connectors.create(connectors.Create(name=name, mode="Live"), s, m)
        row = repo()
    elif row.enabled:
        connectors.update(s, row)
        s.commit()
    if not row or not row.enabled or row.failures or not row.synced:
        raise ValueError("Repository unavailable")
    result.update(prs=len(row.data["pulls"]), runs=len(row.data["runs"]), private=row.data["private"])
    return result
