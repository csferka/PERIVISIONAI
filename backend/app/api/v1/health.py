from typing import Annotated, Any

import redis
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.envelope import ok
from app.db.session import get_session

router = APIRouter()


@router.get("/live")
def liveness() -> dict[str, Any]:
    return ok({"status": "ok"})


def _check_postgres(session: Session) -> str:
    try:
        session.execute(text("SELECT 1"))
        return "ok"
    except Exception:
        return "unavailable"


def _check_redis() -> str:
    try:
        redis.Redis.from_url(get_settings().redis_url, socket_connect_timeout=2).ping()
        return "ok"
    except Exception:
        return "unavailable"


@router.get("/ready")
def readiness(session: Annotated[Session, Depends(get_session)]) -> JSONResponse:
    deps = {"postgres": _check_postgres(session), "redis": _check_redis()}
    if all(v == "ok" for v in deps.values()):
        return JSONResponse(ok({"status": "ready", "dependencies": deps}))
    body = ok({"status": "not_ready", "dependencies": deps})
    body["error"] = {"code": "dependencies_unavailable", "message": "A dependency is unavailable."}
    return JSONResponse(body, status_code=503)
