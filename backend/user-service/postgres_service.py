"""
PostgreSQL data access layer for the user (employee directory) service.

`users` is the central employee directory: identity, reporting line
(`manager_id` self-reference), profile fields, and a few lightweight talent
signals (promotion recommendation, attrition risk) that power the manager/HR
analytics views. Connection pooling mirrors the example service (a module-level
connection reused across Lambda invocations); all queries are parameterized.
"""

from psycopg import connect
from psycopg.rows import dict_row

# Module-level connection, pooled across warm Lambda invocations.
PG_CONN = None
# Ensures the table exists; reset whenever a new connection is opened.
_SCHEMA_READY = False

# Canonical employee-directory schema. MUST stay identical to the copy in
# login-service/postgres_service.py (both use IF NOT EXISTS).
CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id             SERIAL PRIMARY KEY,
    name           TEXT NOT NULL,
    email          TEXT NOT NULL UNIQUE,
    role           TEXT NOT NULL DEFAULT 'employee',
    manager_id     INTEGER REFERENCES users(id),
    department     TEXT,
    job_title      TEXT,
    location       TEXT,
    phone          TEXT,
    hire_date      DATE,
    career_goals   TEXT,
    promotion_recommended BOOLEAN NOT NULL DEFAULT FALSE,
    promotion_note TEXT,
    attrition_risk TEXT,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""

# Columns accepted on insert / update, and the columns returned to clients.
INSERTABLE = (
    "name", "email", "role", "manager_id", "department", "job_title",
    "location", "phone", "hire_date", "career_goals", "attrition_risk",
)
RETURNING = (
    "id, name, email, role, manager_id, department, job_title, location, "
    "phone, hire_date, career_goals, promotion_recommended, promotion_note, "
    "attrition_risk, created_at"
)


def _get_conn(config):
    """Returns a live, pooled connection, ensuring the schema exists once per container."""
    global PG_CONN, _SCHEMA_READY
    if PG_CONN is None or PG_CONN.closed:
        PG_CONN = connect(config, row_factory=dict_row, autocommit=True)
        _SCHEMA_READY = False

    if not _SCHEMA_READY:
        with PG_CONN.cursor() as cur:
            cur.execute(CREATE_TABLE_SQL)
        _SCHEMA_READY = True

    return PG_CONN


def create_user(config, data):
    """Inserts an employee from the allowed fields in `data` and returns the row."""
    global PG_CONN
    cols = [c for c in INSERTABLE if c in data]
    placeholders = ", ".join(["%s"] * len(cols))
    values = [data[c] for c in cols]
    try:
        conn = _get_conn(config)
        with conn.cursor() as cur:
            cur.execute(
                f"INSERT INTO users ({', '.join(cols)}) VALUES ({placeholders}) "
                f"RETURNING {RETURNING}",
                values,
            )
            return cur.fetchone()
    except Exception:
        PG_CONN = None
        raise


def list_users(config, ids=None, manager_id=None, search=None):
    """
    Returns employees, optionally filtered:
      - ids: restrict to this list of user ids (None = no id filter)
      - manager_id: only direct reports of this manager
      - search: case-insensitive match on name, email, department or job_title
    Passing ids=[] returns an empty list (used to scope a caller to nobody).
    """
    global PG_CONN
    if ids is not None and len(ids) == 0:
        return []

    clauses, params = [], []
    if ids is not None:
        clauses.append("id = ANY(%s)")
        params.append(list(ids))
    if manager_id is not None:
        clauses.append("manager_id = %s")
        params.append(manager_id)
    if search:
        clauses.append(
            "(name ILIKE %s OR email ILIKE %s OR department ILIKE %s "
            "OR job_title ILIKE %s)"
        )
        like = f"%{search}%"
        params.extend([like, like, like, like])

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    try:
        conn = _get_conn(config)
        with conn.cursor() as cur:
            cur.execute(f"SELECT {RETURNING} FROM users {where} ORDER BY id", params)
            return cur.fetchall()
    except Exception:
        PG_CONN = None
        raise


def get_user(config, user_id):
    """Returns a single employee by id, or None if not found."""
    global PG_CONN
    try:
        conn = _get_conn(config)
        with conn.cursor() as cur:
            cur.execute(f"SELECT {RETURNING} FROM users WHERE id = %s", (user_id,))
            return cur.fetchone()
    except Exception:
        PG_CONN = None
        raise


def update_user(config, user_id, fields):
    """
    Updates the provided columns for an employee and returns the updated row,
    or None if the user does not exist. `fields` may include the talent-signal
    columns (promotion_recommended, promotion_note) in addition to INSERTABLE.
    """
    global PG_CONN
    updatable = INSERTABLE + ("promotion_recommended", "promotion_note")
    cols = [c for c in updatable if c in fields]
    if not cols:
        return get_user(config, user_id)

    set_clause = ", ".join(f"{c} = %s" for c in cols)
    values = [fields[c] for c in cols]
    values.append(user_id)
    try:
        conn = _get_conn(config)
        with conn.cursor() as cur:
            cur.execute(
                f"UPDATE users SET {set_clause} WHERE id = %s RETURNING {RETURNING}",
                values,
            )
            return cur.fetchone()
    except Exception:
        PG_CONN = None
        raise


def delete_user(config, user_id):
    """Deletes an employee by id. Returns True if a row was deleted, else False."""
    global PG_CONN
    try:
        conn = _get_conn(config)
        with conn.cursor() as cur:
            cur.execute("DELETE FROM users WHERE id = %s", (user_id,))
            return cur.rowcount > 0
    except Exception:
        PG_CONN = None
        raise


def team_member_ids(config, manager_id):
    """Returns the ids of the direct reports of `manager_id` (excludes the manager)."""
    global PG_CONN
    try:
        conn = _get_conn(config)
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM users WHERE manager_id = %s", (manager_id,))
            return [r["id"] for r in cur.fetchall()]
    except Exception:
        PG_CONN = None
        raise


def promotion_candidates(config):
    """Returns employees flagged as recommended for promotion."""
    return _filtered(config, "promotion_recommended = TRUE")


def attrition_risks(config):
    """Returns employees with a medium or high attrition risk."""
    return _filtered(config, "attrition_risk IN ('medium', 'high')")


def _filtered(config, where):
    global PG_CONN
    try:
        conn = _get_conn(config)
        with conn.cursor() as cur:
            cur.execute(f"SELECT {RETURNING} FROM users WHERE {where} ORDER BY id")
            return cur.fetchall()
    except Exception:
        PG_CONN = None
        raise


def org_stats(config):
    """Returns organization-wide headcount statistics for HR reporting."""
    global PG_CONN
    try:
        conn = _get_conn(config)
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) AS n FROM users")
            headcount = cur.fetchone()["n"]

            cur.execute(
                "SELECT COALESCE(department, 'Unassigned') AS department, "
                "count(*) AS n FROM users GROUP BY department ORDER BY n DESC"
            )
            by_department = cur.fetchall()

            cur.execute("SELECT role, count(*) AS n FROM users GROUP BY role")
            by_role = {r["role"]: r["n"] for r in cur.fetchall()}

            cur.execute(
                "SELECT COALESCE(attrition_risk, 'unset') AS risk, count(*) AS n "
                "FROM users GROUP BY attrition_risk"
            )
            attrition = {r["risk"]: r["n"] for r in cur.fetchall()}

            cur.execute("SELECT count(*) AS n FROM users WHERE promotion_recommended")
            promotion_candidates_count = cur.fetchone()["n"]

            return {
                "headcount": headcount,
                "by_department": by_department,
                "by_role": by_role,
                "attrition": attrition,
                "promotion_candidates": promotion_candidates_count,
            }
    except Exception:
        PG_CONN = None
        raise
