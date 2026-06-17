"""Analytics / reporting endpoints across the services, with role gating."""

import pytest

from conftest import body_of, load_service, make_event


def _claims(role, employee_id=1):
    return {"sub": employee_id, "role": role, "employee_id": employee_id,
            "exp": 9999999999, "email": f"{role}@acme.com"}


def _as(svc, monkeypatch, role, employee_id=1):
    monkeypatch.setattr(svc, "get_claims", lambda e: _claims(role, employee_id))


# --- User service: org stats / promotion / attrition ----------------------- #
def test_hr_sees_org_stats(monkeypatch):
    svc = load_service("user-service")
    _as(svc, monkeypatch, "hr")
    monkeypatch.setattr(svc, "org_stats", lambda config: {
        "headcount": 5, "by_department": [{"department": "Eng", "n": 5}],
        "by_role": {"hr": 1, "manager": 1, "employee": 3},
        "attrition": {"low": 3, "medium": 1, "high": 1},
        "promotion_candidates": 1,
    })
    resp = svc.handler(make_event("GET", "/stats"))
    assert resp["statusCode"] == 200
    data = body_of(resp)
    assert data["headcount"] == 5
    assert data["by_role"]["employee"] == 3


def test_employee_cannot_see_org_stats(monkeypatch):
    svc = load_service("user-service")
    _as(svc, monkeypatch, "employee", 3)
    resp = svc.handler(make_event("GET", "/stats"))
    assert resp["statusCode"] == 403


def test_hr_sees_promotion_candidates(monkeypatch):
    svc = load_service("user-service")
    _as(svc, monkeypatch, "hr")
    monkeypatch.setattr(svc, "promotion_candidates",
                        lambda config: [{"id": 3, "name": "Alex"}])
    resp = svc.handler(make_event("GET", "/promotion-candidates"))
    assert resp["statusCode"] == 200
    assert body_of(resp)["users"][0]["name"] == "Alex"


def test_manager_cannot_see_promotion_candidates(monkeypatch):
    svc = load_service("user-service")
    _as(svc, monkeypatch, "manager", 2)
    resp = svc.handler(make_event("GET", "/promotion-candidates"))
    assert resp["statusCode"] == 403


# --- Performance review analytics ------------------------------------------ #
def test_hr_sees_review_stats(monkeypatch):
    svc = load_service("performance-review-service")
    _as(svc, monkeypatch, "hr")
    monkeypatch.setattr(svc, "review_stats", lambda config, ids: {
        "total": 3, "average_rating": 4.0,
        "by_status": {"final": 2, "draft": 1},
        "rating_distribution": {"3": 1, "4": 1, "5": 1},
    })
    resp = svc.handler(make_event("GET", "/stats"))
    assert resp["statusCode"] == 200
    assert body_of(resp)["average_rating"] == 4.0


def test_manager_review_stats_scoped_to_team(monkeypatch):
    svc = load_service("performance-review-service")
    _as(svc, monkeypatch, "manager", 2)
    monkeypatch.setattr(svc, "team_member_ids", lambda config, mid: [3, 4])
    seen = {}
    monkeypatch.setattr(svc, "review_stats",
                        lambda config, ids: seen.setdefault("ids", ids) or {"total": 0})
    resp = svc.handler(make_event("GET", "/stats"))
    assert resp["statusCode"] == 200
    # Manager scope = team members plus themselves.
    assert set(seen["ids"]) == {2, 3, 4}


def test_employee_cannot_see_review_stats(monkeypatch):
    svc = load_service("performance-review-service")
    _as(svc, monkeypatch, "employee", 3)
    resp = svc.handler(make_event("GET", "/stats"))
    assert resp["statusCode"] == 403


def test_review_rating_must_be_in_range(monkeypatch):
    svc = load_service("performance-review-service")
    _as(svc, monkeypatch, "hr")
    resp = svc.handler(make_event("POST", "/", body={
        "employee_id": 3, "period": "2026-Q2", "rating": 9}))
    assert resp["statusCode"] == 400
    assert "rating" in body_of(resp)["error"]


# --- Training analytics ---------------------------------------------------- #
def test_hr_sees_training_stats(monkeypatch):
    svc = load_service("training-record-service")
    _as(svc, monkeypatch, "hr")
    monkeypatch.setattr(svc, "training_stats", lambda config, ids: {
        "total": 3, "completed": 2, "completion_rate": 0.67,
        "by_status": {"completed": 2, "enrolled": 1},
    })
    resp = svc.handler(make_event("GET", "/stats"))
    assert resp["statusCode"] == 200
    assert body_of(resp)["completion_rate"] == 0.67


def test_employee_cannot_see_training_stats(monkeypatch):
    svc = load_service("training-record-service")
    _as(svc, monkeypatch, "employee", 3)
    resp = svc.handler(make_event("GET", "/stats"))
    assert resp["statusCode"] == 403


# --- Development plan analytics -------------------------------------------- #
def test_hr_sees_plan_stats(monkeypatch):
    svc = load_service("development-plan-service")
    _as(svc, monkeypatch, "hr")
    monkeypatch.setattr(svc, "plan_stats", lambda config, ids: {
        "total": 2, "by_status": {"active": 2}})
    resp = svc.handler(make_event("GET", "/stats"))
    assert resp["statusCode"] == 200
    assert body_of(resp)["by_status"]["active"] == 2


def test_employee_cannot_see_plan_stats(monkeypatch):
    svc = load_service("development-plan-service")
    _as(svc, monkeypatch, "employee", 3)
    resp = svc.handler(make_event("GET", "/stats"))
    assert resp["statusCode"] == 403
