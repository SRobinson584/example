"""Login service: registration, authentication and input validation."""

import pytest

from conftest import body_of, load_service, make_event


@pytest.fixture
def login(monkeypatch):
    """Login service module with its data-access layer mocked (no DB)."""
    svc = load_service("login-service")
    monkeypatch.setattr(svc, "ensure_employee_profile",
                        lambda config, name, email, role="employee": 42)

    def fake_create(config, email, password_hash, name=None,
                    role="employee", employee_id=None):
        return {"id": 7, "email": email, "name": name, "role": role,
                "employee_id": employee_id, "created_at": "2026-01-01"}

    monkeypatch.setattr(svc, "create_auth_user", fake_create)
    # By default no existing account; individual tests override as needed.
    monkeypatch.setattr(svc, "get_auth_user_by_email", lambda config, email: None)
    return svc


def _register(svc, **body):
    return svc.handler(make_event("POST", "/register", body=body))


def _login(svc, **body):
    return svc.handler(make_event("POST", "/login", body=body))


# --- Registration ---------------------------------------------------------- #
def test_register_success_returns_token_and_user(login):
    resp = _register(login, email="New.User@Acme.com", password="hunter2hunter",
                     name="New User")
    assert resp["statusCode"] == 201
    data = body_of(resp)
    assert data["token"]
    # Email is normalised to lower case.
    assert data["user"]["email"] == "new.user@acme.com"
    assert data["user"]["role"] == "employee"
    assert "password_hash" not in data["user"]


def test_register_requires_email_and_password(login):
    assert _register(login, email="", password="").get("statusCode") == 400
    assert _register(login, email="a@b.com").get("statusCode") == 400


def test_register_rejects_short_password(login):
    resp = _register(login, email="a@b.com", password="short")
    assert resp["statusCode"] == 400
    assert "8 characters" in body_of(resp)["error"]


def test_register_rejects_invalid_email(login):
    resp = _register(login, email="not-an-email", password="hunter2hunter")
    assert resp["statusCode"] == 400
    assert "email" in body_of(resp)["error"].lower()


def test_register_duplicate_email_is_409(login, monkeypatch, pg_errors):
    def boom(*a, **k):
        raise pg_errors.UniqueViolation()
    monkeypatch.setattr(login, "create_auth_user", boom)
    resp = _register(login, email="dupe@acme.com", password="hunter2hunter")
    assert resp["statusCode"] == 409


# --- Login ----------------------------------------------------------------- #
def test_login_success(login, monkeypatch):
    stored = login.hash_password("password123")
    monkeypatch.setattr(login, "get_auth_user_by_email", lambda config, email: {
        "id": 3, "email": "alex@acme.com", "password_hash": stored,
        "name": "Alex", "role": "employee", "employee_id": 3,
        "created_at": "2026-01-01",
    })
    resp = _login(login, email="alex@acme.com", password="password123")
    assert resp["statusCode"] == 200
    assert body_of(resp)["token"]


def test_login_wrong_password_is_401(login, monkeypatch):
    stored = login.hash_password("password123")
    monkeypatch.setattr(login, "get_auth_user_by_email", lambda config, email: {
        "id": 3, "email": "alex@acme.com", "password_hash": stored,
        "role": "employee", "employee_id": 3,
    })
    resp = _login(login, email="alex@acme.com", password="wrong-password")
    assert resp["statusCode"] == 401


def test_login_unknown_email_is_401(login):
    # Fixture default get_auth_user_by_email returns None.
    resp = _login(login, email="ghost@acme.com", password="whatever123")
    assert resp["statusCode"] == 401


def test_login_missing_fields_is_400(login):
    assert _login(login, email="a@b.com").get("statusCode") == 400


def test_non_post_method_rejected(login):
    resp = login.handler(make_event("GET", "/login"))
    assert resp["statusCode"] == 405


def test_password_hash_roundtrip(login):
    stored = login.hash_password("correct horse")
    assert login.verify_password("correct horse", stored)
    assert not login.verify_password("wrong horse", stored)
