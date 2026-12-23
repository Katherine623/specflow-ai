"""無狀態 API 的單程序入口限制，僅記錄路由模板與計時。"""

import json
import logging
import time
from hashlib import sha256

from fastapi import Request
from fastapi.responses import JSONResponse

from ..db import env
from ..ratelimit import Window

logger = logging.getLogger("uvicorn.error")
LOGIN_PATHS = {
    "/api/access/sign-in",
    "/api/access/create",
    "/api/access/activate",
    "/api/access/token",
}
# 登入與一般流量各自計數，大量不同的授權標頭無法擠掉登入次數紀錄。
logins = Window()
traffic = Window(capacity=8192)


def exceeded(key, limit, t):
    return traffic.exceeded(key, limit, t)


def client_ip(request: Request):
    """反向代理附加在最後的位址才可信，用戶端自帶的較前段位址不作為計數依據。"""
    hops = [hop.strip() for hop in request.headers.get("x-forwarded-for", "").split(",")]
    hops = [hop for hop in hops if hop]
    if hops:
        return hops[-1][:64]
    return request.client.host if request.client else "local"


def limited(request: Request, path, t):
    ip = client_ip(request)
    if path.rstrip("/") in LOGIN_PATHS and logins.exceeded(ip, 20, t):
        return True
    if path.endswith("/health"):
        return False
    per_token = max(1, int(env("API_REQUESTS_PER_MINUTE", "600")))
    per_ip = max(1, int(env("API_IP_REQUESTS_PER_MINUTE", str(per_token * 5))))
    # 先以來源位址計數，輪換授權標頭也受同一上限約束。
    if traffic.exceeded(("ip", ip), per_ip, t):
        return True
    credential = request.headers.get("authorization")
    return bool(
        credential and traffic.exceeded(("token", sha256(credential.encode()).digest()), per_token, t)
    )


async def guard(request: Request, call_next):
    start = time.monotonic()
    path = request.url.path
    if not path.startswith("/api/"):
        return await call_next(request)
    if limited(request, path, start):
        return JSONResponse({"detail": "Retry later"}, 429, headers={"Retry-After": "60"})
    length = request.headers.get("content-length", "0")
    if not length.isdigit() or len(length) > 10 or int(length) > 2097152:
        return JSONResponse({"detail": "Payload too large"}, 413)
    result = await call_next(request)
    result.headers["Cache-Control"] = "no-store"
    result.headers["X-Content-Type-Options"] = "nosniff"
    result.headers["Referrer-Policy"] = "no-referrer"
    if not path.endswith("/health"):
        logger.info(
            json.dumps(
                {
                    "method": request.method,
                    "route": getattr(request.scope.get("route"), "path", "unknown"),
                    "status": result.status_code,
                    "elapsed_ms": round((time.monotonic() - start) * 1000),
                }
            )
        )
    return result
