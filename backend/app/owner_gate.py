"""私人展示帳號。先驗證 CloudFront 來源和擁有者，再開放既有角色權限。"""

import base64
import hashlib
import hmac
import json
import re
import time
from datetime import date, datetime, timedelta, timezone
from http.cookies import CookieError, SimpleCookie
from pathlib import Path
from secrets import token_urlsafe

from .owner_password import parse_record, verify
from .ratelimit import Window

NAME = "__Host-specflow-owner"
LIFETIME = 3600
UNLOCK_ATTEMPTS = 10
# 每個 Lambda 容器分別計數。來源位址由 aws_entry 在確認 CloudFront 來源後填入。
unlocks = Window()


def signature(key: str, value: str) -> str:
    return hmac.new(key.encode(), f"owner-session:{value}".encode(), hashlib.sha256).hexdigest()


def remaining(event, key):
    jar = SimpleCookie()
    try:
        for part in event.get("cookies") or []:
            jar.load(part)
        if NAME not in jar:
            return 0
        value, mac = jar[NAME].value.rsplit(".", 1)
        ttl = int(value.split(".", 1)[0]) - int(time.time())
        if 0 < ttl <= LIFETIME and mac.isascii() and hmac.compare_digest(signature(key, value), mac):
            return ttl
    except (ValueError, CookieError):
        pass
    return 0


def plausible(event):
    """只檢查 Cookie 格式與期限，不讀取擁有者紀錄；簽章仍由 remaining 驗證。"""
    jar = SimpleCookie()
    try:
        for part in event.get("cookies") or []:
            jar.load(part)
        if NAME not in jar:
            return False
        value, mac = jar[NAME].value.rsplit(".", 1)
        ttl = int(value.split(".", 1)[0]) - int(time.time())
        return 0 < ttl <= LIFETIME and len(mac) == 64
    except (ValueError, CookieError, AttributeError, TypeError):
        return False


def needs_record(event):
    """登入頁狀態、擁有者操作與看似有效的 Cookie 才需要讀取擁有者紀錄。"""
    path = event.get("rawPath", "")
    method = event.get("requestContext", {}).get("http", {}).get("method")
    return (
        path.startswith("/api/owner/") or (path == "/api/access" and method == "GET") or plausible(event)
    )


def response(status, data, cookie=None, headers=None):
    result = {
        "statusCode": status,
        "headers": {"content-type": "application/json", "cache-control": "no-store", **(headers or {})},
        "body": json.dumps(data if isinstance(data, dict) else {"detail": data}),
    }
    if cookie is not None:
        result["cookies"] = [
            f"{NAME}={cookie}; Max-Age={LIFETIME if cookie else 0}; Path=/; Secure; HttpOnly; SameSite=Strict"
        ]
    return result


def presentation(day=None):
    """只調整離線合成案例的日期，保留相對天數和未驗收狀態。"""
    anchor = day or datetime.now(timezone(timedelta(hours=8))).date()
    content = Path(__file__).with_name("presentation.json").read_text(encoding="utf-8")
    shift = anchor - date.fromisoformat(json.loads(content)["date"])
    return json.loads(
        re.sub(
            r"\d{4}-\d{2}-\d{2}",
            lambda match: (date.fromisoformat(match[0]) + shift).isoformat(),
            content,
        )
    )


def authorize(event, key):
    record = parse_record(key)
    if not record:
        return response(403, "Forbidden")
    key = record.key
    path = event.get("rawPath", "")
    headers = event.get("headers") or {}
    supplied = headers.pop("x-specflow-owner", "")
    username = headers.pop("x-specflow-username", "")
    method = event.get("requestContext", {}).get("http", {}).get("method")
    if path.startswith("/api/owner/"):
        if method != "POST":
            return response(405, "Method not allowed")
        if path == "/api/owner/lock":
            return response(200, "Locked", "")
        if path == "/api/owner/unlock":
            ip = event.get("requestContext", {}).get("http", {}).get("sourceIp")
            if ip and unlocks.exceeded(ip, UNLOCK_ATTEMPTS, time.monotonic()):
                return response(429, "Retry later", headers={"retry-after": "60"})
            body = event.pop("body", None)
            if body not in (None, ""):
                try:
                    if not isinstance(body, str) or len(body) > 4096:
                        raise ValueError
                    if event.get("isBase64Encoded"):
                        body = base64.b64decode(body, validate=True).decode("utf-8")
                    data = json.loads(body)
                    username, supplied = data["username"], data["password"]
                except (ValueError, TypeError, KeyError, RecursionError):
                    return response(403, "Invalid credentials")
            elif record.password_hash is not None:
                return response(403, "Invalid credentials")
            if not verify(record, username, supplied):
                return response(403, "Invalid credentials")
            value = f"{int(time.time()) + LIFETIME}.{token_urlsafe(24)}"
            return response(200, "Unlocked", f"{value}.{signature(key, value)}")
    ttl = remaining(event, key)
    if path == "/api/access" and method == "GET":
        # 未登入時只傳回登入頁需要的狀態，不查詢資料庫或列出任何使用者。
        return response(
            200,
            {"owner_locked": True, **({"owner_login": "email"} if record.email_digest else {})}
            if not ttl
            else {"owner": True, "expires_in": ttl, "auto_demo": True, "signup": False},
        )
    if not ttl:
        return response(401, "Owner login required")
    if path == "/api/owner/present":
        # 只傳遞指定範例，同一個回應中清除工作區登入。展示不持有任何憑證。
        return response(200, presentation(), "")
    # 應用程式只使用 Bearer，移除額外憑證以免傳給處理器。
    event.pop("cookies", None)
    headers.pop("cookie", None)
    return None
