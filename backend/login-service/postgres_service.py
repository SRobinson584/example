"""
PostgreSQL data access layer for the login (authentication) service.

Stores credentials in an `auth_users` table, separate from the application
`users` table so the two services do not contend over one schema. Each
credential row carries the user's `role` and a link (`employee_id`) to their
row in the `users` employee directory, so the issued token can embed both and
downstream services can authorize without an extra lookup.

Connection pooling mirrors the example service (a module-level connection reused
across Lambda invocations). All queries are parameterized to avoid SQL injection.
"""

from psycopg import connect
from psycopg.rows import dict_row

# Module-level connection, pooled across warm Lambda invocations.
PG_CONN = None
# Ensures the tables exist; reset whenever a new connection is opened.
_SCHEMA_READY = False

CREATE_AUTH_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS auth_users (
    id             SERIAL PRIMARY KEY,
    email          TEXT NOT NULL UNIQUE,
    password_hash  TEXT NOT NULL,
    name           TEXT,
    role           TEXT NOT NULL DEFAULT 'employee',
    employee_id    INTEGER,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""

# Canonical `users` employee-directory schema. MUST stay identical to the copy
# in user-service/postgres_service.py — both create it with IF NOT EXISTS so
# whichever service runs first wins and the other is a no-op.
CREATE_USERS_TABLE_SQL = """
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


def _get_conn(config):
    """Returns a live, pooled connection, ensuring the schema exists once per container."""
    global PG_CONN, _SCHEMA_READY
    if PG_CONN is None or PG_CONN.closed:
        PG_CONN = connect(config, row_factory=dict_row, autocommit=True)
        _SCHEMA_READY = False

    if not _SCHEMA_READY:
        with PG_CONN.cursor() as cur:
            cur.execute(CREATE_USERS_TABLE_SQL)
            cur.execute(CREATE_AUTH_TABLE_SQL)
        _SCHEMA_READY = True

    return PG_CONN


def ensure_employee_profile(config, name, email, role="employee"):
    """
    Ensures an employee-directory (`users`) row exists for this email and
    returns its id, so a freshly registered account immediately has a profile.

    Idempotent: if a directory row already exists for the email it is reused.
    """
    global PG_CONN
    try:
        conn = _get_conn(config)
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO users (name, email, role) VALUES (%s, %s, %s) "
                "ON CONFLICT (email) DO UPDATE SET name = EXCLUDED.name "
                "RETURNING id",
                (name or email.split("@")[0], email, role),
            )
            return cur.fetchone()["id"]
    except Exception:
        PG_CONN = None
        raise


def create_auth_user(config, email, password_hash, name=None, role="employee",
                     employee_id=None):
    """
    Inserts a new credential row and returns the public fields (no hash).

    Raises psycopg.errors.UniqueViolation if the email already exists.
    """
    global PG_CONN
    try:
        conn = _get_conn(config)
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO auth_users (email, password_hash, name, role, employee_id) "
                "VALUES (%s, %s, %s, %s, %s) "
                "RETURNING id, email, name, role, employee_id, created_at",
                (email, password_hash, name, role, employee_id),
            )
            return cur.fetchone()
    except Exception:
        PG_CONN = None
        raise


def get_auth_user_by_email(config, email):
    """
    Returns the full credential row (including password_hash) for the given
    email, or None if no such user exists.
    """
    global PG_CONN
    try:
        conn = _get_conn(config)
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, email, password_hash, name, role, employee_id, created_at "
                "FROM auth_users WHERE email = %s",
                (email,),
            )
            return cur.fetchone()
    except Exception:
        PG_CONN = None
        raise
