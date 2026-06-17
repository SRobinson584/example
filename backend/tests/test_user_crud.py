"""CRUD operations and field-level rules in the user (directory) service."""

import pytest

from conftest import body_of, load_service, make_event


@pytest.fixture
def user_service():
    return load_service("user-service")


def _claims(role, employee_id=1):
    return {"sub": employee_id, "role": role, "employee_id": employee_id,
            "exp": 9999999999, "email": f"{role}@acme.com"}


def _as(svc, monkeypatch, role, employee_id=1):
    monkeypatch.setattr(svc, "get_claims", lambda e: _claims(role, employee_id))


# --- Create ---------------------------------------------------------------- #
def test_hr_creates_employee(user_service, monkeypatch):
    _as(user_service, monkeypatch, "hr")
    monkeypatch.setattr(user_service, "create_user",
                        lambda config, data: {"id": 9, **data})
    resp = user_service.handler(make_event(
        "POST", "/", body={"name": "Pat Doe", "email": "pat@acme.com",
                            "role": "manager"}))
    assert resp["statusCode"] == 201
    assert body_of(resp)["id"] == 9


def test_create_requires_name_and_email(user_service, monkeypatch):
    _as(user_service, monkeypatch, "hr")
    resp = user_service.handler(make_event("POST", "/", body={"email": "x@acme.com"}))
    assert resp["statusCode"] == 400


def test_create_rejects_invalid_email(user_service, monkeypatch):
    _as(user_service, monkeypatch, "hr")
    resp = user_service.handler(make_event(
        "POST", "/", body={"name": "X", "email": "nope"}))
    assert resp["statusCode"] == 400


def test_create_rejects_invalid_role(user_service, monkeypatch):
    _as(user_service, monkeypatch, "hr")
    resp = user_service.handler(make_event(
        "POST", "/", body={"name": "X", "email": "x@acme.com", "role": "root"}))
    assert resp["statusCode"] == 400
    assert "role" in body_of(resp)["error"]


# --- Read ------------------------------------------------------------------ #
def test_hr_gets_any_employee(user_service, monkeypatch):
    _as(user_service, monkeypatch, "hr")
    monkeypatch.setattr(user_service, "get_user",
                        lambda config, uid: {"id": uid, "name": "A"})
    resp = user_service.handler(make_event("GET", "/4"))
    assert resp["statusCode"] == 200
    assert body_of(resp)["id"] == 4


def test_get_missing_employee_is_404(user_service, monkeypatch):
    _as(user_service, monkeypatch, "hr")
    monkeypatch.setattr(user_service, "get_user", lambda config, uid: None)
    resp = user_service.handler(make_event("GET", "/999"))
    assert resp["statusCode"] == 404


# --- Update ---------------------------------------------------------------- #
def test_employee_updates_only_own_personal_fields(user_service, monkeypatch):
    _as(user_service, monkeypatch, "employee", employee_id=3)
    captured = {}

    def fake_update(config, uid, fields):
        captured["uid"] = uid
        captured["fields"] = fields
        return {"id": uid, **fields}

    monkeypatch.setattr(user_service, "update_user", fake_update)
    resp = user_service.handler(make_event("PUT", "/3", body={
        "name": "Renamed", "location": "Berlin",
        "role": "hr", "department": "Finance",  # privileged fields must be dropped
    }))
    assert resp["statusCode"] == 200
    # Only the self-editable fields reach the data layer.
    assert set(captured["fields"]) <= {"name", "phone", "location"}
    assert "role" not in captured["fields"]
    assert "department" not in captured["fields"]


def test_employee_cannot_update_another_employee(user_service, monkeypatch):
    _as(user_service, monkeypatch, "employee", employee_id=3)
    resp = user_service.handler(make_event("PUT", "/4", body={"name": "X"}))
    assert resp["statusCode"] == 403


def test_manager_can_set_promotion_for_team_member(user_service, monkeypatch):
    _as(user_service, monkeypatch, "manager", employee_id=2)
    monkeypatch.setattr(user_service, "team_member_ids", lambda config, mid: [3, 4])
    captured = {}

    def fake_update(config, uid, fields):
        captured["fields"] = fields
        return {"id": uid, **fields}

    monkeypatch.setattr(user_service, "update_user", fake_update)
    resp = user_service.handler(make_event("PUT", "/3", body={
        "promotion_recommended": True, "promotion_note": "Ready",
        "salary": 1,  # not allowed for a manager — dropped
    }))
    assert resp["statusCode"] == 200
    assert set(captured["fields"]) == {"promotion_recommended", "promotion_note"}


# --- Delete ---------------------------------------------------------------- #
def test_hr_deletes_employee(user_service, monkeypatch):
    _as(user_service, monkeypatch, "hr")
    monkeypatch.setattr(user_service, "delete_user", lambda config, uid: True)
    resp = user_service.handler(make_event("DELETE", "/4"))
    assert resp["statusCode"] == 200


def test_delete_missing_employee_is_404(user_service, monkeypatch):
    _as(user_service, monkeypatch, "hr")
    monkeypatch.setattr(user_service, "delete_user", lambda config, uid: False)
    resp = user_service.handler(make_event("DELETE", "/999"))
    assert resp["statusCode"] == 404
