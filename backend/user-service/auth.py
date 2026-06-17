"""
Shared bearer-token verification for backend services.

Mirrors the token format issued by the login-service:

    base64url(json_payload) "." hex_hmac_sha256(base64url_payload)

where json_payload = {"sub", "email", "role", "employee_id", "exp"}.

This module is intentionally self-contained and stateless so an identical copy
can live in each isolated Lambda service folder (the same way each service
carries its own copy of the PostgreSQL boilerplate). It only *verifies* tokens;
only the login-service issues them.

Typical use in a handler:

    claims = get_claims(event)
    if claims is None:
        return _response(401, {"error": "Authentication required"})
    if not has_role(claims, "manager"):
        return _response(403, {"error": "Forbidden"})
"""

import base64
import hashlib
import hmac
import json
import os
import time

# Must match the login-service signing secret (override in the cloud).
AUTH_SECRET = os.getenv("AUTH_SECRET", "dev-only-secret-change-me")

# Role hierarchy: a higher rank implies every permission of the lower ranks.
ROLE_RANK = {"employee": 1, "manager": 2, "hr": 3}


def _b64url_decode(segment):
    """Decodes a base64url string that may have had its '=' padding stripped."""
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def decode_token(token):
    """Returns the claims dict for a valid, unexpired token, else None."""
    if not token:
        return None
    try:
        body, sig = token.split(".", 1)
    except ValueError:
        return None

    expected = hmac.new(
        AUTH_SECRET.encode(), body.encode(), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return None

    try:
        claims = json.loads(_b64url_decode(body))
    except Exception:  # noqa: BLE001 - any decode/parse failure is an invalid token
        return None

    if int(claims.get("exp", 0)) < int(time.time()):
        return None
    return claims


def get_claims(event):
    """
    Extracts and verifies the bearer token from an API Gateway / Function URL
    style event's headers. Returns the claims dict or None.
    """
    headers = event.get("headers") or {}
    auth = None
    for key, value in headers.items():
        if key.lower() == "authorization":
            auth = value
            break
    if not auth:
        return None

    parts = auth.split(None, 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return decode_token(parts[1])
    # Tolerate a bare token without the "Bearer " prefix.
    return decode_token(auth)


def has_role(claims, minimum):
    """True if the claims' role meets or exceeds the `minimum` role in the hierarchy."""
    if not claims:
        return False
    return ROLE_RANK.get(claims.get("role"), 0) >= ROLE_RANK.get(minimum, 99)


def is_role(claims, role):
    """True if the claims' role is exactly `role`."""
    return bool(claims) and claims.get("role") == role
