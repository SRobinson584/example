"""
Login (authentication) service.

A single Lambda (invoked via a Lambda Function URL, payload format 2.0) that
handles user registration and login backed by PostgreSQL. Passwords are hashed
with PBKDF2-HMAC-SHA256 (Python stdlib, no extra dependencies). On success a
short-lived HMAC-signed bearer token is returned for the frontend to store.

Routing (paths are relative to the /api/login-service prefix added by the proxy
/ CloudFront):

    POST /register   -> create an account   body: {"email", "password", "name"?}
    POST /login      -> authenticate         body: {"email", "password"}
    POST /           -> alias for /login

Responses:
    200/201 {"token", "user": {...}}   400 bad input   401 invalid credentials
    409 email already registered       405 method      500 server error
"""

import base64
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import time

from psycopg import errors as pg_errors

from postgres_service import (
    create_auth_user,
    get_auth_user_by_email,
    ensure_employee_profile,
)

logger = logging.getLogger()
logger.setLevel(logging.INFO)

SERVICE_NAME = "login-service"

# Basic, pragmatic email shape check (not a full RFC validator).
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

PG_CONFIG = (
    f"host={os.getenv('POSTGRES_HOST', 'localhost')} "
    f"port={os.getenv('POSTGRES_PORT', '5432')} "
    f"user={os.getenv('POSTGRES_USER', 'test')} "
    f"password={os.getenv('POSTGRES_PASS', 'test')} "
    f"dbname={os.getenv('POSTGRES_NAME', 'test')} "
    f"connect_timeout=15"
)

# Secret used to sign session tokens. Override in the cloud via env var.
AUTH_SECRET = os.getenv("AUTH_SECRET", "dev-only-secret-change-me")
# Token lifetime in seconds (default 8 hours).
TOKEN_TTL = int(os.getenv("AUTH_TOKEN_TTL", str(8 * 3600)))
# PBKDF2 iteration count.
PBKDF2_ROUNDS = 200_000


# --------------------------------------------------------------------------- #
# Password hashing (PBKDF2-HMAC-SHA256, stored as "salt$hash" hex)
# --------------------------------------------------------------------------- #
def hash_password(password, salt=None):
    """Hashes a password with a per-user salt. Returns "salt$hash" (hex)."""
    salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), PBKDF2_ROUNDS
    )
    return f"{salt}${dk.hex()}"


def verify_password(password, stored):
    """Constant-time check of a password against a stored "salt$hash" value."""
    try:
        salt, _ = stored.split("$", 1)
    except (ValueError, AttributeError):
        return False
    return hmac.compare_digest(stored, hash_password(password, salt))


# --------------------------------------------------------------------------- #
# Session tokens (minimal JWT-like: base64url(payload).hexsig)
# --------------------------------------------------------------------------- #
def _sign(body):
    return hmac.new(AUTH_SECRET.encode(), body.encode(), hashlib.sha256).hexdigest()


def make_token(user):
    """Creates a signed, expiring bearer token for the given user dict.

    The payload carries the role and the linked employee_id so downstream
    services can authorize and scope data without an extra lookup.
    """
    payload = {
        "sub": user["id"],
        "email": user["email"],
        "role": user.get("role", "employee"),
        "employee_id": user.get("employee_id"),
        "exp": int(time.time()) + TOKEN_TTL,
    }
    body = base64.urlsafe_b64encode(json.dumps(payload).encode()).rstrip(b"=").decode()
    return f"{body}.{_sign(body)}"


# --------------------------------------------------------------------------- #
# HTTP helpers
# --------------------------------------------------------------------------- #
def _response(status, body):
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body, default=str),
    }


def _method(event):
    ctx = event.get("requestContext", {})
    if "http" in ctx:
        return ctx["http"].get("method", "GET")
    return event.get("httpMethod", "GET")


def _action(event):
    """Returns the trailing path segment (e.g. 'login' or 'register'), or ''."""
    raw = event.get("rawPath", event.get("path", "/"))
    segments = [s for s in raw.split("/") if s]
    return segments[-1] if segments else ""


def _parse_body(event):
    body = event.get("body")
    if not body:
        return {}
    if isinstance(body, (dict, list)):
        return body
    return json.loads(body)


def _public_user(row):
    """Strips sensitive fields from a credential row."""
    return {"id": row["id"], "email": row["email"], "name": row.get("name"),
            "role": row.get("role", "employee"), "employee_id": row.get("employee_id"),
            "created_at": row.get("created_at")}


# --------------------------------------------------------------------------- #
# Handler
# --------------------------------------------------------------------------- #
def handler(event=None, context=None):
    """Public entry point: unauthenticated health check, request logging, dispatch."""
    event = event or {}
    action = _action(event)
    if action == "health":
        return _response(200, {"status": "ok", "service": SERVICE_NAME})

    response = _handle(event)
    logger.info("%s /%s -> %s", _method(event), action, response.get("statusCode"))
    return response


def _handle(event):
    method = _method(event)
    if method != "POST":
        return _response(405, {"error": f"Method {method} not allowed"})

    action = _action(event)
    try:
        if action == "register":
            return _register(event)
        # Default and /login both authenticate.
        return _login(event)
    except json.JSONDecodeError:
        return _response(400, {"error": "Request body is not valid JSON"})
    except pg_errors.UniqueViolation:
        return _response(409, {"error": "An account with that email already exists"})
    except Exception as e:  # noqa: BLE001
        logger.error("Handler error: %s", str(e))
        return _response(500, {"error": "Internal server error", "message": str(e)})


def _register(event):
    body = _parse_body(event)
    email = (body.get("email") or "").strip().lower()
    password = body.get("password") or ""
    name = body.get("name")

    if not email or not password:
        return _response(400, {"error": "Both 'email' and 'password' are required"})
    if not EMAIL_RE.match(email):
        return _response(400, {"error": "'email' is not a valid email address"})
    if len(password) < 8:
        return _response(400, {"error": "Password must be at least 8 characters"})

    # Self-registration always creates a plain 'employee'. Elevated roles are
    # granted by an HR/Admin via the user-service, never self-selected.
    role = "employee"
    employee_id = ensure_employee_profile(PG_CONFIG, name, email, role)
    user = create_auth_user(
        PG_CONFIG, email, hash_password(password), name, role, employee_id
    )
    return _response(201, {"token": make_token(user), "user": _public_user(user)})


def _login(event):
    body = _parse_body(event)
    email = (body.get("email") or "").strip().lower()
    password = body.get("password") or ""

    if not email or not password:
        return _response(400, {"error": "Both 'email' and 'password' are required"})

    user = get_auth_user_by_email(PG_CONFIG, email)
    # Same response whether the email is unknown or the password is wrong, to
    # avoid leaking which emails are registered.
    if user is None or not verify_password(password, user["password_hash"]):
        return _response(401, {"error": "Invalid email or password"})

    return _response(200, {"token": make_token(user), "user": _public_user(user)})


if __name__ == "__main__":
    reg = handler({
        "requestContext": {"http": {"method": "POST"}},
        "rawPath": "/register",
        "body": json.dumps({"email": "Demo@Example.com", "password": "hunter2hunter", "name": "Demo"}),
    })
    print("REGISTER:", reg)
    print("LOGIN ok:", handler({
        "requestContext": {"http": {"method": "POST"}},
        "rawPath": "/login",
        "body": json.dumps({"email": "demo@example.com", "password": "hunter2hunter"}),
    }))
    print("LOGIN bad:", handler({
        "requestContext": {"http": {"method": "POST"}},
        "rawPath": "/login",
        "body": json.dumps({"email": "demo@example.com", "password": "wrong"}),
    }))
