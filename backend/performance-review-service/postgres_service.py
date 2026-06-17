"""
PostgreSQL data access layer for the performance review CRUD service.

Connection pooling mirrors the example service (a module-level connection reused
across Lambda invocations). The CRUD helpers are generic over the table defined
by the constants below, take/return plain dicts, and use parameterized queries
to avoid SQL injection.
"""

from psycopg import connect
from psycopg.rows import dict_row

# Module-level connection, pooled across warm Lambda invocations.
PG_CONN = None
# Ensures the table exists; reset whenever a new connection is opened.
_SCHEMA_READY = False

TABLE = "performance_reviews"

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS performance_reviews (
    id           SERIAL PRIMARY KEY,
    employee_id  INTEGER NOT NULL,
    reviewer_id  INTEGER,
    period       TEXT NOT NULL,
    rating       INTEGER,
    summary      TEXT,
    status       TEXT NOT NULL DEFAULT 'draft',
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""

# Columns accepted on insert and the columns that may be updated.
INSERTABLE = ("employee_id", "reviewer_id", "period", "rating", "summary", "status")
UPDATABLE = ("employee_id", "reviewer_id", "period", "rating", "summary", "status")
# Columns returned to clients.
RETURNING = (
    "id, employee_id, reviewer_id, period, rating, summary, status, created_at"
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


def create_record(config, data):
    """Inserts a row from the allowed fields in `data` and returns the created row."""
    global PG_CONN
    cols = [c for c in INSERTABLE if c in data]
    placeholders = ", ".join(["%s"] * len(cols))
    values = [data[c] for c in cols]
    try:
        conn = _get_conn(config)
        with conn.cursor() as cur:
            cur.execute(
                f"INSERT INTO {TABLE} ({', '.join(cols)}) VALUES ({placeholders}) "
                f"RETURNING {RETURNING}",
                values,
            )
            return cur.fetchone()
    except Exception:
        PG_CONN = None
        raise


def list_records(config, employee_ids=None):
    """
    Returns rows ordered by id. employee_ids=None returns all rows; a list
    restricts to those employees (an empty list returns nothing).
    """
    global PG_CONN
    if employee_ids is not None and len(employee_ids) == 0:
        return []
    where, params = "", []
    if employee_ids is not None:
        where = "WHERE employee_id = ANY(%s)"
        params.append(list(employee_ids))
    try:
        conn = _get_conn(config)
        with conn.cursor() as cur:
            cur.execute(f"SELECT {RETURNING} FROM {TABLE} {where} ORDER BY id", params)
            return cur.fetchall()
    except Exception:
        PG_CONN = None
        raise


def team_member_ids(config, manager_id):
    """
    Returns the ids of employees who report to `manager_id`, read from the
    shared `users` directory table. Returns [] if the directory is absent.
    """
    global PG_CONN
    if manager_id is None:
        return []
    try:
        conn = _get_conn(config)
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM users WHERE manager_id = %s", (manager_id,))
            return [r["id"] for r in cur.fetchall()]
    except Exception:
        PG_CONN = None
        raise


def get_record(config, record_id):
    """Returns a single row by id, or None if not found."""
    global PG_CONN
    try:
        conn = _get_conn(config)
        with conn.cursor() as cur:
            cur.execute(f"SELECT {RETURNING} FROM {TABLE} WHERE id = %s", (record_id,))
            return cur.fetchone()
    except Exception:
        PG_CONN = None
        raise


def update_record(config, record_id, fields):
    """Updates the allowed fields and returns the updated row, or None if missing."""
    global PG_CONN
    cols = [c for c in UPDATABLE if c in fields]
    if not cols:
        return get_record(config, record_id)

    set_clause = ", ".join(f"{c} = %s" for c in cols)
    values = [fields[c] for c in cols]
    values.append(record_id)
    try:
        conn = _get_conn(config)
        with conn.cursor() as cur:
            cur.execute(
                f"UPDATE {TABLE} SET {set_clause} WHERE id = %s RETURNING {RETURNING}",
                values,
            )
            return cur.fetchone()
    except Exception:
        PG_CONN = None
        raise


def delete_record(config, record_id):
    """Deletes a row by id. Returns True if a row was deleted, else False."""
    global PG_CONN
    try:
        conn = _get_conn(config)
        with conn.cursor() as cur:
            cur.execute(f"DELETE FROM {TABLE} WHERE id = %s", (record_id,))
            return cur.rowcount > 0
    except Exception:
        PG_CONN = None
        raise


def review_stats(config, employee_ids=None):
    """
    Aggregate review analytics for reporting/charts:
      - total: number of reviews in scope
      - average_rating: mean rating (rounded), or None if no rated reviews
      - by_status: {status: count}
      - rating_distribution: {"1".."5": count} for rated reviews

    employee_ids=None aggregates every review (HR); a list scopes to those
    employees (a manager's team). An empty list yields zeroed analytics.
    """
    global PG_CONN
    empty = {"total": 0, "average_rating": None, "by_status": {},
             "rating_distribution": {}}
    if employee_ids is not None and len(employee_ids) == 0:
        return empty

    where, params = "", []
    if employee_ids is not None:
        where = "WHERE employee_id = ANY(%s)"
        params.append(list(employee_ids))

    try:
        conn = _get_conn(config)
        with conn.cursor() as cur:
            cur.execute(
                f"SELECT count(*) AS n, avg(rating)::float AS avg FROM {TABLE} {where}",
                params,
            )
            summary = cur.fetchone()

            cur.execute(
                f"SELECT status, count(*) AS n FROM {TABLE} {where} GROUP BY status",
                params,
            )
            by_status = {r["status"]: r["n"] for r in cur.fetchall()}

            rating_clause = f"{where} AND rating IS NOT NULL" if where \
                else "WHERE rating IS NOT NULL"
            cur.execute(
                f"SELECT rating, count(*) AS n FROM {TABLE} {rating_clause} "
                "GROUP BY rating ORDER BY rating",
                params,
            )
            distribution = {str(r["rating"]): r["n"] for r in cur.fetchall()}

            avg = summary["avg"]
            return {
                "total": summary["n"],
                "average_rating": round(avg, 2) if avg is not None else None,
                "by_status": by_status,
                "rating_distribution": distribution,
            }
    except Exception:
        PG_CONN = None
        raise
