from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError

from . import auth, delivery, jira, jira_events, requests, workflow
from .db import engine, env
from .rc import (
    advice,
    briefing,
    ci,
    connectors,
    coordination,
    copilot,
    hub,
    impact,
    knowledge,
    meetings,
    quality,
    reports,
    risk,
    sources,
    tpm,
    trace,
    work,
    workspace,
)
from .rc.guard import guard
from .rc.providers import Upstream
from .sync import lifespan

app = FastAPI(
    title="SpecFlow AI",
    version="1.0.0-rc.1",
    lifespan=lifespan,
    openapi_url=None if env("HIDE_API_DOCS") == "true" else "/openapi.json",
)
app.middleware("http")(guard)
app.include_router(auth.router, prefix="/api")


@app.exception_handler(IntegrityError)
@app.exception_handler(StaleDataError)
async def conflict(request, exc):
    return JSONResponse(status_code=409, content={"detail": "Conflict. Please refresh."})


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    error = exc.errors()[0]
    return JSONResponse(
        status_code=422, content={"detail": ".".join(map(str, error["loc"])) + " " + error["msg"]}
    )


@app.get("/api/health")
def health():
    with engine.connect() as c:
        c.exec_driver_sql("SELECT 1")
    return {"ok": True}


app.include_router(requests.router, prefix="/api")

app.include_router(workflow.router, prefix="/api")

app.include_router(jira.router, prefix="/api")
app.include_router(delivery.router, prefix="/api")
app.include_router(jira_events.router, prefix="/api")

app.include_router(connectors.router, prefix="/api")

app.include_router(ci.router, prefix="/api")

app.include_router(trace.router, prefix="/api")

app.include_router(impact.router, prefix="/api")
app.include_router(knowledge.router, prefix="/api")

app.include_router(quality.router, prefix="/api")

app.include_router(sources.router, prefix="/api")


@app.exception_handler(Upstream)
async def unavailable(request, exc):
    return JSONResponse(status_code=502, content={"detail": exc.code})


app.include_router(meetings.router, prefix="/api")

app.include_router(risk.router, prefix="/api")

app.include_router(copilot.router, prefix="/api")
app.include_router(advice.router, prefix="/api")

app.include_router(reports.router, prefix="/api")

app.include_router(workspace.router, prefix="/api")
app.include_router(work.router, prefix="/api")
app.include_router(briefing.router, prefix="/api")
app.include_router(coordination.router, prefix="/api")
app.include_router(tpm.router, prefix="/api")
app.include_router(hub.router, prefix="/api")


if env("WEB_ROOT"):
    from pathlib import Path

    from fastapi import HTTPException
    from fastapi.responses import FileResponse
    from fastapi.staticfiles import StaticFiles

    web_root = Path(env("WEB_ROOT"))
    app.mount("/assets", StaticFiles(directory=web_root / "assets"), name="assets")

    # 與 frontend/nginx.conf 及 CloudFront 回應標頭政策相同，單一映像與本機預覽也有相同保護。
    page_headers = {
        "Cache-Control": "no-cache",
        "Content-Security-Policy": (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; "
            "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
        ),
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "X-Content-Type-Options": "nosniff",
        "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
        "Cross-Origin-Opener-Policy": "same-origin",
        "Strict-Transport-Security": "max-age=31536000",
    }

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404, "Not found")
        return FileResponse(
            web_root / ("logo.svg" if path == "logo.svg" else "index.html"),
            headers=page_headers,
        )
