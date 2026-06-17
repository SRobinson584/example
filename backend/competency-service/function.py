"""
Competency service.

A single Lambda (invoked via a Lambda Function URL, payload format 2.0) serving
both the skill *catalog* and each employee's *skills* (level vs target level),
with role-based access control from the bearer token.

Roles:
    employee  - view the catalog and their OWN skills
    manager   - additionally view their team's skills and skill gaps
    hr         - manage the catalog and every employee's skills

Routing (paths are relative to the /api/competency-service prefix):

    GET    /                  -> list the catalog (compat alias for /catalog)
    GET    /catalog           -> list the catalog (any authenticated user)
    POST   /catalog           -> add a competency        (hr)
    GET    /catalog/{id}      -> get one competency
    PUT    /catalog/{id}      -> update a competency      (hr)
    DELETE /catalog/{id}      -> delete a competency      (hr)

    GET    /skills            -> list visible skills (own / team / all by role)
    POST   /skills            -> set an employee's skill  (hr)   body: {"employee_id", "competency_id", "level"?, "target_level"?}
    PUT    /skills/{id}        -> update a skill            (hr)
    DELETE /skills/{id}        -> remove a skill            (hr)

    GET    /skill-gaps         -> skills where level < target (manager: team, hr: all)
"""

import json
import logging
import os

from psycopg import errors as pg_errors

from auth import get_claims, is_role, has_role
from postgres_service import (
    create_competency,
    list_competencies,
    get_competency,
    update_competency,
    delete_competency,
    list_skills,
    get_skill,
    upsert_skill,
    update_skill,
    delete_skill,
    team_member_ids,
)

logger = logging.getLogger()
logger.setLevel(logging.INFO)

SERVICE_NAME = "competency-service"

PG_CONFIG = (
    f"host={os.getenv('POSTGRES_HOST', 'localhost')} "
    f"port={os.getenv('POSTGRES_PORT', '5432')} "
    f"user={os.getenv('POSTGRES_USER', 'test')} "
    f"password={os.getenv('POSTGRES_PASS', 'test')} "
    f"dbname={os.getenv('POSTGRES_NAME', 'test')} "
    f"connect_timeout=15"
)

CATALOG_FIELDS = ("name", "category", "description")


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
    segs = [s for s in _path(event).split("/") if s]
    if segs and segs[0] == "competency-service":
        segs = segs[1:]
    return segs


def _last_segment(event):
    segs = [s for s in _path(event).split("/") if s]
    return segs[-1] if segs else ""


def _parse_body(event):
    body = event.get("body")
    if not body:
        return {}
    if isinstance(body, (dict, list)):
        return body
    return json.loads(body)


def _visible_ids(claims):
    """Employee ids whose skills this caller may see, or None for all (hr)."""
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
    segs = _segments(event)
    resource = segs[0] if segs else "catalog"
    tail = segs[1] if len(segs) > 1 else None
    record_id = int(tail) if (tail and tail.isdigit()) else None

    try:
        if resource == "skill-gaps":
            return _skill_gaps(claims)
        if resource == "skills":
            return _route_skills(claims, event, method, record_id)
        # Default and "catalog" both address the catalog.
        return _route_catalog(claims, event, method, record_id)
    except json.JSONDecodeError:
        return _response(400, {"error": "Request body is not valid JSON"})
    except pg_errors.UniqueViolation:
        return _response(409, {"error": "That competency already exists"})
    except pg_errors.ForeignKeyViolation:
        return _response(409, {"error": "Referenced competency does not exist"})
    except Exception as e:  # noqa: BLE001
        logger.error("Handler error: %s", str(e))
        return _response(500, {"error": "Internal server error", "message": str(e)})


# --------------------------------------------------------------------------- #
# Catalog
# --------------------------------------------------------------------------- #
def _route_catalog(claims, event, method, record_id):
    if method == "GET":
        if record_id is not None:
            comp = get_competency(PG_CONFIG, record_id)
            if comp is None:
                return _response(404, {"error": f"Competency {record_id} not found"})
            return _response(200, comp)
        return _response(200, {"competencies": list_competencies(PG_CONFIG)})

    # All writes to the catalog are HR-only ("manage competencies").
    if not is_role(claims, "hr"):
        return _response(403, {"error": "Only HR may manage the competency catalog"})

    if method == "POST":
        body = _parse_body(event)
        data = {k: body[k] for k in CATALOG_FIELDS if k in body}
        if not data.get("name"):
            return _response(400, {"error": "'name' is required"})
        return _response(201, create_competency(PG_CONFIG, data))
    if method == "PUT":
        if record_id is None:
            return _response(400, {"error": "A competency id is required in the path"})
        body = _parse_body(event)
        fields = {k: body[k] for k in CATALOG_FIELDS if k in body}
        comp = update_competency(PG_CONFIG, record_id, fields)
        if comp is None:
            return _response(404, {"error": f"Competency {record_id} not found"})
        return _response(200, comp)
    if method == "DELETE":
        if record_id is None:
            return _response(400, {"error": "A competency id is required in the path"})
        if not delete_competency(PG_CONFIG, record_id):
            return _response(404, {"error": f"Competency {record_id} not found"})
        return _response(200, {"message": f"Competency {record_id} deleted"})
    return _response(405, {"error": f"Method {method} not allowed"})


# --------------------------------------------------------------------------- #
# Employee skills
# --------------------------------------------------------------------------- #
def _route_skills(claims, event, method, record_id):
    if method == "GET":
        if record_id is not None:
            skill = get_skill(PG_CONFIG, record_id)
            if skill is None:
                return _response(404, {"error": f"Skill {record_id} not found"})
            visible = _visible_ids(claims)
            if visible is not None and skill["employee_id"] not in visible:
                return _response(403, {"error": "You may not view this skill"})
            return _response(200, skill)
        return _response(200, {"skills": list_skills(PG_CONFIG, _visible_ids(claims))})

    # Assigning/altering skill levels is an HR responsibility.
    if not is_role(claims, "hr"):
        return _response(403, {"error": "Only HR may manage employee skills"})

    if method == "POST":
        body = _parse_body(event)
        if not body.get("employee_id") or not body.get("competency_id"):
            return _response(400, {"error": "'employee_id' and 'competency_id' are required"})
        return _response(201, upsert_skill(PG_CONFIG, body))
    if method == "PUT":
        if record_id is None:
            return _response(400, {"error": "A skill id is required in the path"})
        skill = update_skill(PG_CONFIG, record_id, _parse_body(event))
        if skill is None:
            return _response(404, {"error": f"Skill {record_id} not found"})
        return _response(200, skill)
    if method == "DELETE":
        if record_id is None:
            return _response(400, {"error": "A skill id is required in the path"})
        if not delete_skill(PG_CONFIG, record_id):
            return _response(404, {"error": f"Skill {record_id} not found"})
        return _response(200, {"message": f"Skill {record_id} deleted"})
    return _response(405, {"error": f"Method {method} not allowed"})


def _skill_gaps(claims):
    if not has_role(claims, "manager"):
        return _response(403, {"error": "Only managers and HR may view skill gaps"})
    gaps = list_skills(PG_CONFIG, _visible_ids(claims), gaps_only=True)
    return _response(200, {"skill_gaps": gaps})
