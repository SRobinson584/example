"""Role-based access control: token handling and per-role gating in handlers."""

import pytest

from conftest import body_of, load_service, make_event


@pytest.fixture
def user_service():
    return load_service("user-service")


def _claims(role, employee_id=1):
    return {"sub": employee_id, "email": f"{role}@acme.com", "role": role,
            "employee_id": employee_id, "exp": 9999999999}


# --- Role hierarchy helpers ------------------------------------------------ #
def test_has_role_hierarchy(user_service):
    hr = _claims("hr")
    manager = _claims("manager")
    employee = _claims("employee")
    assert user_service.has_role(hr, "manager")      # hr outranks manager
    assert user_service.has_role(manager, "employee")
    assert not user_service.has_role(employee, "manager")
    assert not user_service.has_role(None, "employee")


def test_is_role_is_exact(user_service):
    assert user_service.is_role(_claims("hr"), "hr")
    assert not user_service.is_role(_claims("manager"), "hr")


# --- Token verification ---------------------------------------------------- #
def test_valid_token_is_accepted_end_to_end(user_service, monkeypatch):
    # Issue a real signed token with the login service and verify the
    # user-service accepts it (both share the default AUTH_SECRET).
    login = load_service("login-service")
    token = login.make_token({"id": 3, "email": "alex@acme.com",
                              "role": "hr", "employee_id": 3})
    user_service = load_service("user-service")  # reload after login load
    monkeypatch.setattr(user_service, "org_stats", lambda config: {"headcount": 0})
    resp = user_service.handler(make_event("GET", "/stats", token=token))
    assert resp["statusCode"] == 200


def test_missing_token_is_401(user_service):
    resp = user_service.handler(make_event("GET", "/"))
    assert resp["statusCode"] == 401


def test_tampered_token_is_401(user_service):
    resp = user_service.handler(make_event("GET", "/", token="garbage.signature"))
    assert resp["statusCode"] == 401


# --- Per-role gating in the user service ----------------------------------- #
def test_employee_cannot_list_directory(user_service, monkeypatch):
    monkeypatch.setattr(user_service, "get_claims", lambda e: _claims("employee", 3))
    resp = user_service.handler(make_event("GET", "/"))
    assert resp["statusCode"] == 403


def test_manager_can_list_their_team(user_service, monkeypatch):
    monkeypatch.setattr(user_service, "get_claims", lambda e: _claims("manager", 2))
    monkeypatch.setattr(user_service, "team_member_ids", lambda config, mid: [3, 4])
    monkeypatch.setattr(user_service, "list_users",
                        lambda config, **kw: [{"id": 3}, {"id": 4}])
    resp = user_service.handler(make_event("GET", "/"))
    assert resp["statusCode"] == 200
    assert len(body_of(resp)["users"]) == 2


def test_employee_cannot_create_employee(user_service, monkeypatch):
    monkeypatch.setattr(user_service, "get_claims", lambda e: _claims("employee", 3))
    resp = user_service.handler(
        make_event("POST", "/", body={"name": "X", "email": "x@acme.com"}))
    assert resp["statusCode"] == 403


def test_employee_cannot_delete(user_service, monkeypatch):
    monkeypatch.setattr(user_service, "get_claims", lambda e: _claims("employee", 3))
    resp = user_service.handler(make_event("DELETE", "/4"))
    assert resp["statusCode"] == 403
