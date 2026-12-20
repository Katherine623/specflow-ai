"""無狀態 API 的單程序入口限制，僅記錄路由模板與計時。"""

import json
import logging
import time
from collections import OrderedDict, deque
from hashlib import sha256

from fastapi import Request
from fastapi.responses import JSONResponse

from ..db import env

logger = logging.getLogger("uvicorn.error")
windows = OrderedDict()


def exceeded(key, limit, t):
    bucket = windows.setdefault(key, deque())
    windows.move_to_end(key)
    if len(windows) > 4096:
        windows.popitem(last=False)
    while bucket and bucket[0] <= t - 60:
        bucket.popleft()
    if len(bucket) >= limit:
        return True
    bucket.append(t)
    return False


async def guard(request: Request, call_next):
    start = time.monotonic()
    path = request.url.path
    if not path.startswith("/api/"):
        return await call_next(request)
    if path.rstrip("/") in {"/api/access/sign-in", "/api/access/create", "/api/access/activate"}:
        source = request.client.host if request.client else "local"
        if exceeded(("login", source), 20, start):
            return JSONResponse({"detail": "Retry later"}, 429, headers={"Retry-After": "60"})
    if not path.endswith("/health"):
        key = sha256(
            request.headers.get(
                "authorization", request.client.host if request.client else "local"
            ).encode()
        ).digest()
        if exceeded(key, max(1, int(env("API_REQUESTS_PER_MINUTE", "600"))), start):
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
