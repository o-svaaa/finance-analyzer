import os
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo

from app.main import app


@pytest.fixture
def client(monkeypatch):
    dsn = os.getenv("TEST_DATABASE_URL")
    if not dsn:
        pytest.fail("Set TEST_DATABASE_URL to a PostgreSQL test database.")

    # Each test owns its schema, including when tests are run concurrently.
    schema = f"test_finance_{uuid4().hex}"
    identifier = sql.Identifier(schema)
    with psycopg.connect(dsn, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(identifier))
        try:
            monkeypatch.setenv("DATABASE_URL", make_conninfo(dsn, options=f"-c search_path={schema}"))
            monkeypatch.delenv("SECURE_COOKIE", raising=False)
            with TestClient(app, follow_redirects=False) as browser:
                yield browser
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(identifier))
