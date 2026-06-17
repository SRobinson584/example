"""Health check: every service answers GET /health 200 without authentication."""

import pytest

from conftest import body_of, load_service, make_event

SERVICES = [
    "login-service",
    "user-service",
    "performance-review-service",
    "training-record-service",
    "development-plan-service",
    "competency-service",
]


@pytest.mark.parametrize("name", SERVICES)
def test_health_ok_without_auth(name):
    svc = load_service(name)
    resp = svc.handler(make_event("GET", "/health"))
    assert resp["statusCode"] == 200
    data = body_of(resp)
    assert data["status"] == "ok"
    assert data["service"] == name
