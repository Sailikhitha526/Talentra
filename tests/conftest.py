"""Shared pytest fixtures for Talentra automated test suites."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import psycopg2
import pytest
from fastapi.testclient import TestClient
from psycopg2.extras import RealDictCursor

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from talentra_api import app


def open_db_conn(dict_cursor: bool = False) -> psycopg2.extensions.connection:
    kwargs: dict[str, object] = {"dbname": os.getenv("PGDATABASE", "talentra")}
    for env_key, kw in (("PGUSER", "user"), ("PGHOST", "host"), ("PGPORT", "port")):
        val = os.getenv(env_key)
        if val:
            kwargs[kw] = val
    if dict_cursor:
        kwargs["cursor_factory"] = RealDictCursor
    return psycopg2.connect(**kwargs)


@pytest.fixture()
def db_conn():
    """Provide a PostgreSQL connection rolled back after every test."""
    conn = open_db_conn()
    conn.autocommit = False
    try:
        yield conn
    finally:
        conn.rollback()
        conn.close()


@pytest.fixture()
def api_client() -> TestClient:
    return TestClient(app)
