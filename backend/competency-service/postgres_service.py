"""
PostgreSQL data access layer for the competency service.

Two related resources live here:

  * `competencies` - the skill *catalog* (e.g. "Python", "Leadership"), with a
    unique name. Managed by HR.
  * `employee_competencies` - a join table giving each employee a current
    `level` and a `target_level` per competency. The difference powers the
    "skill gap" views used by managers and HR.

Connection pooling mirrors the example service; all queries are parameterized.
"""

from psycopg import connect
from psycopg.rows import dict_row

PG_CONN = None
_SCHEMA_READY = False

CREATE_CATALOG_SQL = """
CREATE TABLE IF NOT EXISTS competencies (
    id           SERIAL PRIMARY KEY,
    name         TEXT NOT NULL UNIQUE,
    category     TEXT,
    description  TEXT,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""

CREATE_SKILLS_SQL = """
CREATE TABLE IF NOT EXISTS employee_competencies (
    id             SERIAL PRIMARY KEY,
    employee_id    INTEGER NOT NULL,
    competency_id  INTEGER NOT NULL REFERENCES competencies(id) ON DELETE CASCADE,
    level          INTEGER NOT NULL DEFAULT 1,
    target_level   INTEGER NOT NULL DEFAULT 3,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (employee_id, competency_id)
)
"""

CATALOG_COLS = ("name", "category", "description")
CATALOG_RETURNING = "id, name, category, description, created_at"

SKILL_COLS = ("employee_id", "competency_id", "level", "target_level")
# Skills are always returned joined with the catalog name/category for display.
SKILL_SELECT = """
SELECT ec.id, ec.employee_id, ec.competency_id, ec.level, ec.target_level,
       ec.created_at, c.name AS competency_name, c.category
FROM employee_competencies ec
JOIN competencies c ON c.id = ec.competency_id
"""


def _get_conn(config):
    """Returns a live, pooled connection, ensuring the schema exists once per container."""
    global PG_CONN, _SCHEMA_READY
    if PG_CONN is None or PG_CONN.closed:
        PG_CONN = connect(config, row_factory=dict_row, autocommit=True)
        _SCHEMA_READY = False

    if not _SCHEMA_READY:
        with PG_CONN.cursor() as cur:
            cur.execute(CREATE_CATALOG_SQL)
            cur.execute(CREATE_SKILLS_SQL)
        _SCHEMA_READY = True

    return PG_CONN


# --------------------------------------------------------------------------- #
# Catalog (competencies)
# --------------------------------------------------------------------------- #
def create_competency(config, data):
    global PG_CONN
    cols = [c for c in CATALOG_COLS if c in data]
    placeholders = ", ".join(["%s"] * len(cols))
    values = [data[c] for c in cols]
    try:
        conn = _get_conn(config)
        with conn.cursor() as cur:
            cur.execute(
                f"INSERT INTO competencies ({', '.join(cols)}) VALUES ({placeholders}) "
                f"RETURNING {CATALOG_RETURNING}",
                values,
            )
            return cur.fetchone()
    except Exception:
        PG_CONN = None
        raise


def list_competencies(config):
    global PG_CONN
    try:
        conn = _get_conn(config)
        with conn.cursor() as cur:
            cur.execute(f"SELECT {CATALOG_RETURNING} FROM competencies ORDER BY name")
            return cur.fetchall()
    except Exception:
        PG_CONN = None
        raise


def get_competency(config, comp_id):
    global PG_CONN
    try:
        conn = _get_conn(config)
        with conn.cursor() as cur:
            cur.execute(
                f"SELECT {CATALOG_RETURNING} FROM competencies WHERE id = %s", (comp_id,)
            )
            return cur.fetchone()
    except Exception:
        PG_CONN = None
        raise


def update_competency(config, comp_id, fields):
    global PG_CONN
    cols = [c for c in CATALOG_COLS if c in fields]
    if not cols:
        return get_competency(config, comp_id)
    set_clause = ", ".join(f"{c} = %s" for c in cols)
    values = [fields[c] for c in cols] + [comp_id]
    try:
        conn = _get_conn(config)
        with conn.cursor() as cur:
            cur.execute(
                f"UPDATE competencies SET {set_clause} WHERE id = %s "
                f"RETURNING {CATALOG_RETURNING}",
                values,
            )
            return cur.fetchone()
    except Exception:
        PG_CONN = None
        raise


def delete_competency(config, comp_id):
    global PG_CONN
    try:
        conn = _get_conn(config)
        with conn.cursor() as cur:
            cur.execute("DELETE FROM competencies WHERE id = %s", (comp_id,))
            return cur.rowcount > 0
    except Exception:
        PG_CONN = None
        raise


# --------------------------------------------------------------------------- #
# Employee skills (employee_competencies)
# --------------------------------------------------------------------------- #
def list_skills(config, employee_ids=None, gaps_only=False):
    """
    Returns employee skills joined with their catalog name/category.
      - employee_ids: None for all, a list to restrict (empty list -> nothing)
      - gaps_only: only rows where level < target_level (skill gaps)
    """
    global PG_CONN
    if employee_ids is not None and len(employee_ids) == 0:
        return []
    clauses, params = [], []
    if employee_ids is not None:
        clauses.append("ec.employee_id = ANY(%s)")
        params.append(list(employee_ids))
    if gaps_only:
        clauses.append("ec.level < ec.target_level")
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    try:
        conn = _get_conn(config)
        with conn.cursor() as cur:
            cur.execute(f"{SKILL_SELECT} {where} ORDER BY ec.employee_id, c.name", params)
            return cur.fetchall()
    except Exception:
        PG_CONN = None
        raise


def get_skill(config, skill_id):
    global PG_CONN
    try:
        conn = _get_conn(config)
        with conn.cursor() as cur:
            cur.execute(f"{SKILL_SELECT} WHERE ec.id = %s", (skill_id,))
            return cur.fetchone()
    except Exception:
        PG_CONN = None
        raise


def upsert_skill(config, data):
    """
    Inserts or updates an employee's level/target for a competency
    (unique per employee_id + competency_id) and returns the joined row.
    """
    global PG_CONN
    try:
        conn = _get_conn(config)
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO employee_competencies "
                "(employee_id, competency_id, level, target_level) "
                "VALUES (%s, %s, %s, %s) "
                "ON CONFLICT (employee_id, competency_id) DO UPDATE SET "
                "level = EXCLUDED.level, target_level = EXCLUDED.target_level "
                "RETURNING id",
                (
                    data["employee_id"],
                    data["competency_id"],
                    data.get("level", 1),
                    data.get("target_level", 3),
                ),
            )
            new_id = cur.fetchone()["id"]
        return get_skill(config, new_id)
    except Exception:
        PG_CONN = None
        raise


def update_skill(config, skill_id, fields):
    global PG_CONN
    cols = [c for c in ("level", "target_level") if c in fields]
    if not cols:
        return get_skill(config, skill_id)
    set_clause = ", ".join(f"{c} = %s" for c in cols)
    values = [fields[c] for c in cols] + [skill_id]
    try:
        conn = _get_conn(config)
        with conn.cursor() as cur:
            cur.execute(
                f"UPDATE employee_competencies SET {set_clause} WHERE id = %s RETURNING id",
                values,
            )
            row = cur.fetchone()
        return get_skill(config, skill_id) if row else None
    except Exception:
        PG_CONN = None
        raise


def delete_skill(config, skill_id):
    global PG_CONN
    try:
        conn = _get_conn(config)
        with conn.cursor() as cur:
            cur.execute("DELETE FROM employee_competencies WHERE id = %s", (skill_id,))
            return cur.rowcount > 0
    except Exception:
        PG_CONN = None
        raise


def team_member_ids(config, manager_id):
    """Returns the ids of employees reporting to `manager_id` from the `users` table."""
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
