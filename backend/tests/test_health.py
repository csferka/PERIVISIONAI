from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.session import get_session
from app.main import app

client = TestClient(app)


def test_liveness_uses_standard_envelope() -> None:
    response = client.get("/api/v1/health/live")

    assert response.status_code == 200
    assert response.json() == {"data": {"status": "ok"}, "error": None, "meta": {}}


def test_readiness_reports_dependencies(session: Session) -> None:
    app.dependency_overrides[get_session] = lambda: session
    try:
        response = client.get("/api/v1/health/ready")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["data"]["dependencies"] == {"postgres": "ok", "redis": "ok"}


def test_unknown_route_is_enveloped_404() -> None:
    response = client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    body = response.json()
    assert body["data"] is None
    assert body["error"]["code"] == "not_found"
