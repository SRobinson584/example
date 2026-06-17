"""
Shared pytest fixtures / helpers for the backend service unit tests.

Each Lambda service lives in its own folder and carries its own copies of
`function.py`, `postgres_service.py` and `auth.py` (they are deployed in
isolation). To test them we import each `function.py` on its own, exactly the
way `_local_dev_server.py` does at runtime, clearing the cached module names so
one service's copies never leak into another's.

The tests are pure unit tests: they stub the PostgreSQL driver (so no real
`psycopg` or database is needed) and monkeypatch the data-access functions, so
they run anywhere with just pytest installed.
"""

import importlib
import json
import os
import sys
import types

import pytest

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _install_fake_psycopg():
    """Register a minimal in-memory `psycopg` so service modules import cleanly.

    Tests mock `postgres_service`, so the real driver and a live database are
    never used. `connect()` raises loudly if a test forgets to mock something.
    """
    psycopg = types.ModuleType("psycopg")
    errors = types.ModuleType("psycopg.errors")

    class Error(Exception):
        pass

    class UniqueViolation(Error):
        pass

    class ForeignKeyViolation(Error):
        pass

    errors.Error = Error
    errors.UniqueViolation = UniqueViolation
    errors.ForeignKeyViolation = ForeignKeyViolation

    rows = types.ModuleType("psycopg.rows")
    rows.dict_row = object()

    def connect(*args, **kwargs):
        raise RuntimeError(
            "Unit tests must mock postgres_service; no real database is available."
        )

    psycopg.connect = connect
    psycopg.errors = errors
    psycopg.rows = rows

    sys.modules["psycopg"] = psycopg
    sys.modules["psycopg.errors"] = errors
    sys.modules["psycopg.rows"] = rows


# Install the stub at import time, before any service module is loaded.
_install_fake_psycopg()


def load_service(name):
    """Import backend/{name}/function.py in isolation and return the module."""
    svc_dir = os.path.join(BACKEND_DIR, name)
    for mod in ("function", "postgres_service", "auth"):
        sys.modules.pop(mod, None)
    sys.path.insert(0, svc_dir)
    try:
        return importlib.import_module("function")
    finally:
        sys.path.remove(svc_dir)


def make_event(method="GET", path="/", body=None, token=None, query=None):
    """Build an API-Gateway-v2 (Function URL) style event for a handler."""
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return {
        "version": "2.0",
        "rawPath": path,
        "requestContext": {"http": {"method": method, "path": path}},
        "headers": headers,
        "queryStringParameters": query,
        "body": json.dumps(body) if body is not None else None,
    }


def body_of(response):
    """Parse a handler response's JSON body into a Python object."""
    return json.loads(response["body"])


@pytest.fixture
def pg_errors():
    """The stubbed psycopg.errors module, for simulating DB integrity errors."""
    return sys.modules["psycopg.errors"]
