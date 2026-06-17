"""
Performance review CRUD service.

A single Lambda (invoked via a Lambda Function URL, payload format 2.0) backing
performance reviews in PostgreSQL, with role-based access control from the
bearer token:

    employee  - read-only, and only their own reviews
    manager   - create / edit / read reviews for their team
    hr         - full access to every review, including delete

Routing (paths are relative to the /api/performance-review-service prefix):

    POST   /            -> create a review   body: {"employee_id", "period", "reviewer_id"?, "rating"?, "summary"?, "status"?}
    GET    /            -> list visible reviews (own / team / all by role)
    GET    /{id}        -> get one review (subject to visibility)
    PUT    /{id}        -> update a review   (manager/hr)
    DELETE /{id}        -> delete a review   (hr only)
"""

import json
import logging
import os

from psycopg import errors as pg_errors

from auth import get_claims, is_role, has_role
from postgres_service import (
    create_record,
    list_records,
    get_record,
    update_record,
    delete_record,
    team_member_ids,
    review_stats,
)

logger = logging.getLogger()
logger.setLevel(logging.INFO)

SERVICE_NAME = "performance-review-service"

PG_CONFIG = (
    f"host={os.getenv('POSTGRES_HOST', 'localhost')} "
    f"port={os.getenv('POSTGRES_PORT', '5432')} "
    f"user={os.getenv('POSTGRES_USER', 'test')} "
    f"password={os.getenv('POSTGRES_PASS', 'test')} "
    f"dbname={os.getenv('POSTGRES_NAME', 'test')} "
    f"connect_timeout=15"
)

ALLOWED_FIELDS = ("employee_id", "reviewer_id", "period", "rating", "summary", "status")
REQUIRED_FIELDS = ("employee_id", "period")
VALID_STATUSES = ("draft", "in_progress", "final")
RATING_MIN, RATING_MAX = 1, 5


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


def _last_segment(event):
    segments = [s for s in _path(event).split("/") if s]
    return segments[-1] if segments else ""


def _extract_id(event):
    last = _last_segment(event)
    return int(last) if last.isdigit() else None


def _validate(fields):
    """Returns an error string for an invalid rating/status, else None."""
    rating = fields.get("rating")
    if rating is not None and rating != "":
        try:
            rating = int(rating)
        except (TypeError, ValueError):
            return "'rating' must be an integer"
        if not RATING_MIN <= rating <= RATING_MAX:
            return f"'rating' must be between {RATING_MIN} and {RATING_MAX}"
    status = fields.get("status")
    if status is not None and status not in VALID_STATUSES:
        return f"'status' must be one of: {', '.join(VALID_STATUSES)}"
    return None


def _parse_body(event):
    body = event.get("body")
    if not body:
        return {}
    if isinstance(body, (dict, list)):
        return body
    return json.loads(body)


def _visible_ids(claims):
    """Employee ids whose reviews this caller may see, or None for all (hr)."""
    if is_role(claims, "hr"):
        return None
    own = claims.get("employee_id")
    if is_role(claims, "manager"):
        ids = team_member_ids(PG_CONFIG, own)
        return ids + [own] if own is not None else ids
    return [own] if own is not None else []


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
    record_id = _extract_id(event)

    try:
        if method == "GET" and _last_segment(event) == "stats":
            return _stats(claims)
        if method == "POST":
            return _create(claims, event)
        if method == "GET":
            return _get_one(claims, record_id) if record_id is not None else _list(claims)
        if method == "PUT":
            return _update(claims, event, record_id)
        if method == "DELETE":
            return _delete(claims, record_id)
        return _response(405, {"error": f"Method {method} not allowed"})
    except json.JSONDecodeError:
        return _response(400, {"error": "Request body is not valid JSON"})
    except pg_errors.ForeignKeyViolation:
        return _response(409, {"error": "Referenced record does not exist"})
    except Exception as e:  # noqa: BLE001
        logger.error("Handler error: %s", str(e))
        return _response(500, {"error": "Internal server error", "message": str(e)})


def _list(claims):
    return _response(200, {"performance_reviews": list_records(PG_CONFIG, _visible_ids(claims))})


def _stats(claims):
    """Analytics: review counts, average rating and distributions.

    HR sees the whole organization; a manager sees their own team. Employees
    are not given an aggregate view.
    """
    if not has_role(claims, "manager"):
        return _response(403, {"error": "Only managers and HR may view review analytics"})
    return _response(200, review_stats(PG_CONFIG, _visible_ids(claims)))


def _get_one(claims, record_id):
    record = get_record(PG_CONFIG, record_id)
    if record is None:
        return _response(404, {"error": f"Performance review {record_id} not found"})
    visible = _visible_ids(claims)
    if visible is not None and record["employee_id"] not in visible:
        return _response(403, {"error": "You may not view this review"})
    return _response(200, record)


def _create(claims, event):
    # Employees cannot author reviews; only managers (for their team) and HR.
    if not has_role(claims, "manager"):
        return _response(403, {"error": "Only managers and HR may create reviews"})

    body = _parse_body(event)
    data = {k: body[k] for k in ALLOWED_FIELDS if k in body}
    missing = [f for f in REQUIRED_FIELDS if data.get(f) in (None, "")]
    if missing:
        return _response(400, {"error": f"Missing required field(s): {', '.join(missing)}"})
    error = _validate(data)
    if error:
        return _response(400, {"error": error})

    if is_role(claims, "manager"):
        visible = _visible_ids(claims) or []
        if data["employee_id"] not in visible:
            return _response(403, {"error": "Managers may only review their own team"})
        # Stamp the reviewer as the manager when not explicitly provided.
        data.setdefault("reviewer_id", claims.get("employee_id"))

    return _response(201, create_record(PG_CONFIG, data))


def _update(claims, event, record_id):
    if record_id is None:
        return _response(400, {"error": "An id is required in the path"})
    if not has_role(claims, "manager"):
        return _response(403, {"error": "Only managers and HR may edit reviews"})

    record = get_record(PG_CONFIG, record_id)
    if record is None:
        return _response(404, {"error": f"Performance review {record_id} not found"})
    if is_role(claims, "manager") and record["employee_id"] not in (_visible_ids(claims) or []):
        return _response(403, {"error": "Managers may only edit their team's reviews"})

    body = _parse_body(event)
    fields = {k: body[k] for k in ALLOWED_FIELDS if k in body}
    if not fields:
        return _response(400, {"error": "No updatable fields provided"})
    error = _validate(fields)
    if error:
        return _response(400, {"error": error})

    return _response(200, update_record(PG_CONFIG, record_id, fields))


def _delete(claims, record_id):
    if not is_role(claims, "hr"):
        return _response(403, {"error": "Only HR may delete reviews"})
    if record_id is None:
        return _response(400, {"error": "An id is required in the path"})
    if not delete_record(PG_CONFIG, record_id):
        return _response(404, {"error": f"Performance review {record_id} not found"})
    return _response(200, {"message": f"Performance review {record_id} deleted"})
