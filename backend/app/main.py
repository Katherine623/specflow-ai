from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError

from . import auth, delivery, jira, jira_events, requests, workflow
from .db import engine
from .sync import lifespan

app = FastAPI(title="SpecFlow AI", version="0.2.0", lifespan=lifespan)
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
