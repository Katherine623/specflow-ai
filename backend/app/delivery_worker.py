"""私人站專用 Lambda。只接受指定測試資料，不開放任意 HTTP 代理。"""

import json
import os
import re
import time
from datetime import datetime

import httpx

from .jira_oauth import allowed
from .rc import providers


def request_for(provider, spec, item):
    req = httpx.Request(item["method"], item["url"], content=item["body"].encode())
    url = str(req.url).split("?")[0]
    if provider == "jira":
        if not allowed(req, spec):
            raise ValueError
        if req.method == "POST":
            data = json.loads(req.content)
            f = data["fields"]
            if (
                set(data) != {"fields"}
                or set(f) != {"project", "issuetype", "summary", "description", "labels", "priority"}
                or len(req.content) > 120000
                or not any(re.fullmatch(r"sf-[a-f0-9-]{36}", x) for x in f["labels"])
            ):
                raise ValueError
            return httpx.Request("POST", url, json=data)
        return req
    if req.method != "GET" or req.content:
        raise ValueError
    if provider == "confluence":
        expected = (
            "https://api.atlassian.com/ex/confluence/"
            + spec["id"]
            + "/wiki/api/v2/pages/"
            + spec["page"]
        )
        if url != expected or list(req.url.params.multi_items()) != [("body-format", "storage")]:
            raise ValueError
        return req
    if provider == "salesforce":
        expected = spec["base"] + "/services/data/v61.0/query"
        if url != expected or not re.fullmatch(
            r"https://[a-z0-9-]+-dev-ed\.develop\.my\.salesforce\.com", spec["base"]
        ):
            raise ValueError
        if not re.fullmatch("[0-9]{8}", spec["case"]):
            raise ValueError
        query = (
            "SELECT Id,CaseNumber,Subject,Description,Priority,Status,CreatedDate,LastModifiedDate,AccountId FROM Case WHERE CaseNumber = '"
            + spec["case"]
            + "' AND AccountId = null AND ContactId = null LIMIT 1"
        )
        return httpx.Request("GET", expected, params={"q": query})
    raise ValueError


def read_secret(name):
    import boto3

    client = boto3.client("secretsmanager")
    ref = os.environ[name.upper() + "_SECRET_ARN"]
    data = json.loads(client.get_secret_value(SecretId=ref)["SecretString"])
    return data, lambda value: client.put_secret_value(SecretId=ref, SecretString=json.dumps(value))


def refresh(provider, spec, save, force=False):
    if not force and spec.get("expires", 0) > time.time() + 300:
        return spec["access"]
    import uuid

    import boto3

    db = boto3.client("dynamodb")
    table = os.environ["LOCK_TABLE"]
    key = {"provider": {"S": provider}}
    nonce = {"S": uuid.uuid4().hex}
    now = int(time.time())
    db.put_item(
        TableName=table,
        Item={**key, "lease": nonce, "until_ts": {"N": str(now + 70)}},
        ConditionExpression="attribute_not_exists(#pk) OR until_ts < :now",
        ExpressionAttributeNames={"#pk": "provider"},
        ExpressionAttributeValues={":now": {"N": str(now)}},
    )
    try:
        current, store = read_secret(provider)
        return rotate(provider, current, store, force and spec.get("access") == current.get("access"))
    finally:
        db.delete_item(
            TableName=table,
            Key=key,
            ConditionExpression="#l = :nonce",
            ExpressionAttributeNames={"#l": "lease"},
            ExpressionAttributeValues={":nonce": nonce},
        )


def rotate(provider, spec, save, force=False):
    if not force and spec.get("expires", 0) > time.time() + 300:
        return spec["access"]
    body = {k: spec[k] for k in ("client_id", "refresh_token")}
    if spec.get("client_secret"):
        body["client_secret"] = spec["client_secret"]
    body["grant_type"] = "refresh_token"
    if provider == "salesforce":
        r = httpx.post(spec["base"] + "/services/oauth2/token", data=body, timeout=8, trust_env=False)
    else:
        r = httpx.post("https://auth.atlassian.com/oauth/token", json=body, timeout=8, trust_env=False)
    data = r.raise_for_status().json()
    if provider == "salesforce":
        if data["instance_url"] != spec["base"]:
            raise ValueError
    elif not data.get("refresh_token"):
        raise ValueError
    spec.update(
        access=data["access_token"],
        refresh_token=data.get("refresh_token", spec["refresh_token"]),
        expires=int(time.time()) + int(data.get("expires_in", 3600)),
    )
    save(spec)
    return spec["access"]


def github(spec, item):
    import jwt

    repo = spec["repo"]
    if item != {"repo": repo} or not re.fullmatch("[a-z0-9-]+/specflow-integration-lab", repo):
        raise ValueError
    now = int(time.time())
    token = jwt.encode(
        {"iat": now - 60, "exp": now + 480, "iss": spec["client_id"]}, spec["pem"], algorithm="RS256"
    )
    perms = {"contents": "read", "pull_requests": "read", "actions": "read", "metadata": "read"}
    with httpx.Client(
        base_url="https://api.github.com",
        timeout=8,
        trust_env=False,
        headers={"Authorization": "Bearer " + token},
    ) as client:
        ins = client.get("/repos/" + repo + "/installation").raise_for_status().json()
        if (
            ins["id"] != spec["installation"]
            or ins["repository_selection"] != "selected"
            or ins.get("suspended_at")
        ):
            raise ValueError
        grant = (
            client.post(
                "/app/installations/" + str(int(ins["id"])) + "/access_tokens",
                json={"repository_ids": [spec["rid"]], "permissions": perms},
            )
            .raise_for_status()
            .json()
        )
        if any(grant["permissions"].get(k) != v for k, v in perms.items()):
            raise ValueError
        if datetime.fromisoformat(grant["expires_at"]).timestamp() <= time.time() + 60:
            raise ValueError
        meta = (
            client.get("/repos/" + repo, headers={"Authorization": "Bearer " + grant["token"]})
            .raise_for_status()
            .json()
        )
        if not meta["private"] or meta["id"] != spec["rid"]:
            raise ValueError
    os.environ["GITHUB_REPOSITORIES"] = repo
    os.environ["GITHUB_INSTALLATION_TOKEN"] = grant["token"]
    try:
        return {"data": providers.github_live(repo)}
    finally:
        os.environ.pop("GITHUB_INSTALLATION_TOKEN", None)


def handle(event, context):
    try:
        name = event["provider"]
        if name not in ("jira", "confluence", "github", "salesforce"):
            raise ValueError
        spec, save = read_secret(name)
        item = event["input"]
        if name in ("jira", "confluence") and item == {"renew": True}:
            refresh(name, spec, save)
            return {"ok": True}
        if name == "github":
            return github(spec, item)
        req = request_for(name, spec, item)
        with httpx.Client(timeout=8, trust_env=False, follow_redirects=False) as c:
            req.headers["Authorization"] = "Bearer " + refresh(name, spec, save)
            response = c.send(req)
            if req.method == "GET" and response.status_code == 401:
                req.headers["Authorization"] = "Bearer " + refresh(name, spec, save, True)
                response = c.send(req)
            if len(response.content) > 4000000:
                raise ValueError
            value = response.json() if response.is_success else {}
            if (
                name == "salesforce"
                and response.is_success
                and any(x["CaseNumber"] != spec["case"] or x.get("AccountId") for x in value["records"])
            ):
                raise ValueError
            return {
                "status": response.status_code,
                "data": value,
                "headers": {
                    k: v for k, v in response.headers.items() if k == "retry-after" and v.isdigit()
                },
            }
    except Exception:  # noqa: BLE001 - 不回傳上游錯誤或憑證
        return {"error": "unavailable"}
