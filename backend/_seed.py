#!/usr/bin/env python
"""
Seed the local PostgreSQL database with demo accounts and data so the app is
immediately usable end-to-end.

It connects directly to PostgreSQL (same env vars / defaults as the services),
creates every table, wipes them for a clean, deterministic seed, and inserts a
small organization spanning the three roles:

    HR / Admin   hr@acme.com        Dana Reyes
    Manager      manager@acme.com   Morgan Lee
    Employee     employee@acme.com  Alex Chen

    (plus two directory-only reports, Sam Patel and Jordan Kim, to give the
     manager/HR team and analytics views something to show)

All demo accounts share the password:  password123

Usage (requires a reachable PostgreSQL and `pip install "psycopg[binary]"`):

    python backend/_seed.py

This is a dev convenience only (underscore-prefixed, never deployed). It does
NOT go through the services' RBAC — it writes straight to the tables.
"""

import hashlib
import os
import secrets

from psycopg import connect
from psycopg.rows import dict_row

PG_CONFIG = (
    f"host={os.getenv('POSTGRES_HOST', 'localhost')} "
    f"port={os.getenv('POSTGRES_PORT', '5432')} "
    f"user={os.getenv('POSTGRES_USER', 'test')} "
    f"password={os.getenv('POSTGRES_PASS', 'test')} "
    f"dbname={os.getenv('POSTGRES_NAME', 'test')} "
    f"connect_timeout=15"
)

DEMO_PASSWORD = "password123"
PBKDF2_ROUNDS = 200_000  # must match login-service/function.py


def hash_password(password):
    """PBKDF2-HMAC-SHA256, stored as "salt$hash" hex (matches login-service)."""
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), PBKDF2_ROUNDS
    )
    return f"{salt}${dk.hex()}"


# Full DDL for every table the services use, so seeding works on a fresh DB.
DDL = [
    """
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
    """,
    """
    CREATE TABLE IF NOT EXISTS auth_users (
        id             SERIAL PRIMARY KEY,
        email          TEXT NOT NULL UNIQUE,
        password_hash  TEXT NOT NULL,
        name           TEXT,
        role           TEXT NOT NULL DEFAULT 'employee',
        employee_id    INTEGER,
        created_at     TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    """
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
    """,
    """
    CREATE TABLE IF NOT EXISTS development_plans (
        id           SERIAL PRIMARY KEY,
        employee_id  INTEGER NOT NULL,
        title        TEXT NOT NULL,
        description  TEXT,
        status       TEXT NOT NULL DEFAULT 'active',
        target_date  DATE,
        created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS training_records (
        id            SERIAL PRIMARY KEY,
        employee_id   INTEGER NOT NULL,
        course_name   TEXT NOT NULL,
        provider      TEXT,
        status        TEXT NOT NULL DEFAULT 'enrolled',
        completed_at  DATE,
        created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS competencies (
        id           SERIAL PRIMARY KEY,
        name         TEXT NOT NULL UNIQUE,
        category     TEXT,
        description  TEXT,
        created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS employee_competencies (
        id             SERIAL PRIMARY KEY,
        employee_id    INTEGER NOT NULL,
        competency_id  INTEGER NOT NULL REFERENCES competencies(id) ON DELETE CASCADE,
        level          INTEGER NOT NULL DEFAULT 1,
        target_level   INTEGER NOT NULL DEFAULT 3,
        created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
        UNIQUE (employee_id, competency_id)
    )
    """,
]

TABLES = [
    "employee_competencies", "competencies", "training_records",
    "development_plans", "performance_reviews", "auth_users", "users",
]


def seed():
    conn = connect(PG_CONFIG, row_factory=dict_row, autocommit=True)
    with conn.cursor() as cur:
        # Drop first so an older/stale local schema is replaced cleanly (the
        # services use CREATE TABLE IF NOT EXISTS and would not migrate it).
        # This is a destructive dev-only reset.
        cur.execute("DROP TABLE IF EXISTS " + ", ".join(TABLES) + " CASCADE")
        for stmt in DDL:
            cur.execute(stmt)

        # --- Employee directory (ids assigned 1..5 in this order) ----------- #
        cur.execute("""
            INSERT INTO users (name, email, role, manager_id, department,
                               job_title, location, phone, hire_date,
                               career_goals, promotion_recommended,
                               promotion_note, attrition_risk)
            VALUES
            ('Dana Reyes', 'hr@acme.com', 'hr', NULL, 'People Operations',
             'HR Director', 'New York', '+1-202-555-0100', '2019-03-04',
             'Build a best-in-class talent function.', FALSE, NULL, 'low'),
            ('Morgan Lee', 'manager@acme.com', 'manager', 1, 'Engineering',
             'Engineering Manager', 'London', '+44-20-7946-0102', '2020-07-15',
             'Grow into a director role.', FALSE, NULL, 'low'),
            ('Alex Chen', 'employee@acme.com', 'employee', 2, 'Engineering',
             'Software Engineer', 'London', '+44-20-7946-0110', '2022-01-10',
             'Become a senior engineer and mentor others.', TRUE,
             'Consistently exceeds expectations; ready for senior.', 'low'),
            ('Sam Patel', 'sam.patel@acme.com', 'employee', 2, 'Engineering',
             'Software Engineer', 'Manchester', '+44-161-555-0120', '2023-05-22',
             'Move into a tech lead position.', FALSE, NULL, 'medium'),
            ('Jordan Kim', 'jordan.kim@acme.com', 'employee', 2, 'Engineering',
             'Junior Engineer', 'London', '+44-20-7946-0130', '2024-09-02',
             'Strengthen core engineering fundamentals.', FALSE, NULL, 'high')
        """)

        # --- Credentials for the three role demo accounts ------------------- #
        for email, name, role, emp_id in [
            ("hr@acme.com", "Dana Reyes", "hr", 1),
            ("manager@acme.com", "Morgan Lee", "manager", 2),
            ("employee@acme.com", "Alex Chen", "employee", 3),
        ]:
            cur.execute(
                "INSERT INTO auth_users (email, password_hash, name, role, employee_id) "
                "VALUES (%s, %s, %s, %s, %s)",
                (email, hash_password(DEMO_PASSWORD), name, role, emp_id),
            )

        # --- Competency catalog (ids 1..5) ---------------------------------- #
        cur.execute("""
            INSERT INTO competencies (name, category, description) VALUES
            ('Python', 'Engineering', 'Backend development in Python.'),
            ('SQL', 'Engineering', 'Relational databases and query design.'),
            ('Communication', 'Soft Skills', 'Clear written and verbal communication.'),
            ('Leadership', 'Management', 'Leading and motivating a team.'),
            ('Project Management', 'Management', 'Planning and delivering projects.')
        """)

        # --- Employee skills (level vs target; some are gaps) --------------- #
        cur.execute("""
            INSERT INTO employee_competencies
                (employee_id, competency_id, level, target_level) VALUES
            (3, 1, 4, 4),   -- Alex: Python, met
            (3, 2, 2, 4),   -- Alex: SQL, gap
            (3, 3, 3, 4),   -- Alex: Communication, gap
            (4, 1, 3, 4),   -- Sam: Python, gap
            (4, 4, 2, 3),   -- Sam: Leadership, gap
            (5, 3, 4, 4),   -- Jordan: Communication, met
            (5, 5, 1, 3)    -- Jordan: Project Management, gap
        """)

        # --- Performance reviews (reviewer = manager Morgan, id 2) ---------- #
        cur.execute("""
            INSERT INTO performance_reviews
                (employee_id, reviewer_id, period, rating, summary, status) VALUES
            (3, 2, '2026-Q1', 4, 'Strong delivery and ownership this quarter.', 'final'),
            (4, 2, '2026-Q1', 3, 'Solid contributor; growing steadily.', 'final'),
            (5, 2, '2026-Q1', 5, 'Exceptional ramp-up for a junior engineer.', 'draft')
        """)

        # --- Development plans / goals -------------------------------------- #
        cur.execute("""
            INSERT INTO development_plans
                (employee_id, title, description, status, target_date) VALUES
            (3, 'Improve SQL proficiency',
             'Complete advanced SQL training and lead a query-tuning effort.',
             'active', '2026-09-30'),
            (4, 'Lead a small project',
             'Own delivery of a feature end-to-end to build tech-lead skills.',
             'active', '2026-12-15')
        """)

        # --- Training records ----------------------------------------------- #
        cur.execute("""
            INSERT INTO training_records
                (employee_id, course_name, provider, status, completed_at) VALUES
            (3, 'Advanced SQL', 'Internal Academy', 'enrolled', NULL),
            (4, 'Leadership 101', 'Coursera', 'completed', '2026-02-28'),
            (5, 'Engineering Onboarding', 'Internal Academy', 'completed', '2024-10-01')
        """)

    conn.close()
    print("Seed complete.")
    print("Demo accounts (password: %s):" % DEMO_PASSWORD)
    print("  HR/Admin  -> hr@acme.com")
    print("  Manager   -> manager@acme.com")
    print("  Employee  -> employee@acme.com")


if __name__ == "__main__":
    seed()
