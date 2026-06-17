"""
User (employee directory) service.

A single Lambda (invoked via a Lambda Function URL, payload format 2.0) that
serves the employee directory and the manager/HR talent analytics, with
role-based access control enforced from the bearer token.

Roles (hierarchy employee < manager < hr):
    employee  - view/update only their own profile (limited personal fields)
    manager   - view their team, recommend promotions for team members
    hr         - full CRUD on every employee + organization-wide analytics

Routing (paths are relative to the /api/user-service prefix):

    GET    /me                    -> the caller's own profile (any role)
    GET    /                      -> list employees (manager: team, hr: all; supports ?search=)
    GET    /team                  -> manager/hr: direct reports
    GET    /stats                 -> hr: organization-wide statistics
    GET    /promotion-candidates  -> hr: employees recommended for promotion
    GET    /attrition-risks       -> hr: employees at medium/high attrition risk
    GET    /{id}                  -> one employee (self, team, or any for hr)
    POST   /                      -> hr: create an employee
    PUT    /{id}                  -> update (self: personal details; manager: promotion
                                      recommendation for team; hr: any field)
    DELETE /{id}                  -> hr: delete an employee
"""

import json
import logging
import os
import re

from psycopg import errors as pg_errors

from auth import get_claims, has_role, is_role
from postgres_service import (
    create_user,
    list_users,
    get_user,
    update_user,
    delete_user,
    team_member_ids,
    promotion_candidates,
    attrition_risks,
    org_stats,
)

logger = logging.getLogger()
logger.setLevel(logging.INFO)

SERVICE_NAME = "user-service"

# Basic, pragmatic email shape check (not a full RFC validator).
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
# Roles an HR/Admin may assign to an employee directory record.
VALID_ROLES = ("employee", "manager", "hr")
# Accepted attrition-risk levels, when provided.
VALID_RISKS = ("low", "medium", "high")

PG_CONFIG = (
    f"host={os.getenv('POSTGRES_HOST', 'localhost')} "
    f"port={os.getenv('POSTGRES_PORT', '5432')} "
    f"user={os.getenv('POSTGRES_USER', 'test')} "
    f"password={os.getenv('POSTGRES_PASS', 'test')} "
    f"dbname={os.getenv('POSTGRES_NAME', 'test')} "
    f"connect_timeout=15"
)

# Personal fields an employee is allowed to change on their own profile.
SELF_EDITABLE = ("name", "phone", "location")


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


def _path(event):
    if "rawPath" in event:
        return event["rawPath"]
    return event.get("path", "/")


def _segments(event):
    """Returns the non-empty path segments, dropping a leading 'user-service'."""
    segs = [s for s in _path(event).split("/") if s]
    if segs and segs[0] == "user-service":
        segs = segs[1:]
    return segs


def _last_segment(event):
    segs = [s for s in _path(event).split("/") if s]
    return segs[-1] if segs else ""


def _query(event):
    return event.get("queryStringParameters") or {}


def _parse_body(event):
    body = event.get("body")
    if not body:
        return {}
    if isinstance(body, (dict, list)):
        return body
    return json.loads(body)


def handler(event=None, context=None):
    """Public entry point: unauthenticated health check, request logging, dispatch."""
    event = event or {}
    if _last_segment(event) == "health":
        return _response(200, {"status": "ok", "service": SERVICE_NAME})

    response = _handle(event)
    logger.info("%s %s -> %s", _method(event), _path(event), response.get("statusCode"))
    return response


def _handle(event):
    claims = get_claims(event)
    if claims is None:
        return _response(401, {"error": "Authentication required"})

    method = _method(event)
    segs = _segments(event)
    # The trailing segment is either an action keyword or a numeric id.
    tail = segs[-1] if segs else None
    record_id = int(tail) if (tail and tail.isdigit()) else None
    action = tail if (tail and not tail.isdigit()) else None

    try:
        if method == "GET":
            if action == "me":
                return _get_me(claims)
            if action == "team":
                return _list_team(claims)
            if action == "stats":
                return _stats(claims)
            if action == "promotion-candidates":
                return _promotion_candidates(claims)
            if action == "attrition-risks":
                return _attrition_risks(claims)
            if record_id is not None:
                return _get_one(claims, record_id)
            return _list(claims, event)
        if method == "POST":
            return _create(claims, event)
        if method == "PUT":
            return _update(claims, event, record_id)
        if method == "DELETE":
            return _delete(claims, record_id)
        return _response(405, {"error": f"Method {method} not allowed"})
    except json.JSONDecodeError:
        return _response(400, {"error": "Request body is not valid JSON"})
    except pg_errors.UniqueViolation:
        return _response(409, {"error": "An employee with that email already exists"})
    except Exception as e:  # noqa: BLE001
        logger.error("Handler error: %s", str(e))
        return _response(500, {"error": "Internal server error", "message": str(e)})


# --------------------------------------------------------------------------- #
# Visibility helpers
# --------------------------------------------------------------------------- #
def _visible_ids(claims):
    """
    The set of employee ids this caller may view, or None to mean "all".
    hr -> all; manager -> own team plus self; employee -> just self.
    """
    if is_role(claims, "hr"):
        return None
    own = claims.get("employee_id")
    if is_role(claims, "manager"):
        ids = team_member_ids(PG_CONFIG, own) if own is not None else []
        if own is not None:
            ids = ids + [own]
        return ids
    return [own] if own is not None else []


# --------------------------------------------------------------------------- #
# Read operations
# --------------------------------------------------------------------------- #
def _get_me(claims):
    own = claims.get("employee_id")
    if own is None:
        return _response(404, {"error": "No employee profile linked to this account"})
    user = get_user(PG_CONFIG, own)
    if user is None:
        return _response(404, {"error": "Employee profile not found"})
    return _response(200, user)


def _list(claims, event):
    search = _query(event).get("search")
    if is_role(claims, "hr"):
        return _response(200, {"users": list_users(PG_CONFIG, search=search)})
    if is_role(claims, "manager"):
        return _response(200, {"users": list_users(PG_CONFIG, ids=_visible_ids(claims),
                                                   search=search)})
    return _response(403, {"error": "Employees cannot list other employees"})


def _list_team(claims):
    if not has_role(claims, "manager"):
        return _response(403, {"error": "Only managers and HR can view a team"})
    own = claims.get("employee_id")
    return _response(200, {"users": list_users(PG_CONFIG, manager_id=own)})


def _get_one(claims, record_id):
    visible = _visible_ids(claims)
    if visible is not None and record_id not in visible:
        return _response(403, {"error": "You may not view this employee"})
    user = get_user(PG_CONFIG, record_id)
    if user is None:
        return _response(404, {"error": f"Employee {record_id} not found"})
    return _response(200, user)


def _stats(claims):
    if not is_role(claims, "hr"):
        return _response(403, {"error": "Only HR may view organization statistics"})
    return _response(200, org_stats(PG_CONFIG))


def _promotion_candidates(claims):
    if not is_role(claims, "hr"):
        return _response(403, {"error": "Only HR may view promotion candidates"})
    return _response(200, {"users": promotion_candidates(PG_CONFIG)})


def _attrition_risks(claims):
    if not is_role(claims, "hr"):
        return _response(403, {"error": "Only HR may view attrition risks"})
    return _response(200, {"users": attrition_risks(PG_CONFIG)})


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #
def _validate_employee(body, require=()):
    """
    Returns an error message string for the first validation problem, or None
    if the (subset of) employee fields present in `body` are all acceptable.
    `require` lists fields that must be present and non-empty.
    """
    for field in require:
        value = body.get(field)
        if value is None or (isinstance(value, str) and not value.strip()):
            return f"'{field}' is required"
    email = body.get("email")
    if email is not None and not EMAIL_RE.match(str(email).strip()):
        return "'email' is not a valid email address"
    role = body.get("role")
    if role is not None and role not in VALID_ROLES:
        return f"'role' must be one of: {', '.join(VALID_ROLES)}"
    risk = body.get("attrition_risk")
    if risk is not None and risk not in VALID_RISKS:
        return f"'attrition_risk' must be one of: {', '.join(VALID_RISKS)}"
    return None


# --------------------------------------------------------------------------- #
# Write operations
# --------------------------------------------------------------------------- #
def _create(claims, event):
    if not is_role(claims, "hr"):
        return _response(403, {"error": "Only HR may create employees"})
    body = _parse_body(event)
    error = _validate_employee(body, require=("name", "email"))
    if error:
        return _response(400, {"error": error})
    return _response(201, create_user(PG_CONFIG, body))


def _update(claims, event, record_id):
    if record_id is None:
        return _response(400, {"error": "An employee id is required in the path"})
    body = _parse_body(event)

    # HR may update any field on anyone.
    if is_role(claims, "hr"):
        error = _validate_employee(body)
        if error:
            return _response(400, {"error": error})
        fields = body
    # An employee may update only their own limited personal details.
    elif record_id == claims.get("employee_id"):
        fields = {k: body[k] for k in SELF_EDITABLE if k in body}
        if not fields:
            return _response(400, {"error": "You may only update: "
                                            + ", ".join(SELF_EDITABLE)})
    # A manager may recommend (or retract) promotion for a team member only.
    elif is_role(claims, "manager") and record_id in (_visible_ids(claims) or []):
        allowed = ("promotion_recommended", "promotion_note")
        fields = {k: body[k] for k in allowed if k in body}
        if not fields:
            return _response(403, {"error": "Managers may only set a promotion "
                                            "recommendation on team members"})
    else:
        return _response(403, {"error": "You may not update this employee"})

    user = update_user(PG_CONFIG, record_id, fields)
    if user is None:
        return _response(404, {"error": f"Employee {record_id} not found"})
    return _response(200, user)


def _delete(claims, record_id):
    if not is_role(claims, "hr"):
        return _response(403, {"error": "Only HR may delete employees"})
    if record_id is None:
        return _response(400, {"error": "An employee id is required in the path"})
    if not delete_user(PG_CONFIG, record_id):
        return _response(404, {"error": f"Employee {record_id} not found"})
    return _response(200, {"message": f"Employee {record_id} deleted"})
