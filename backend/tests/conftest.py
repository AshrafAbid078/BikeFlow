"""Native PostgreSQL and verified release fixtures for backend integration."""

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import inspect

from backend.app.config import Settings
from backend.app.config import test_database_url as guarded_url
from backend.app.db import engine_for
from backend.app.main import create_app
from backend.app.migrate import upgrade, verify_test_connection


@pytest.fixture(scope="session")
def pg_url():
    url = guarded_url(os.getenv("TEST_DATABASE_URL"), os.getenv("DATABASE_URL"))
    engine = engine_for(url)
    try:
        with engine.connect() as connection:
            verify_test_connection(connection, url)
            if inspect(connection).get_table_names():
                pytest.fail(
                    "Backend integration requires a fresh, empty test database."
                )
        with TestClient(create_app(Settings(url))) as client:
            assert client.get("/health").json() == {"status": "ok"}
            assert (
                client.get("/ready").json()["error"]["code"] == "DATABASE_UNAVAILABLE"
            )
            upgrade(url, test=True)
            assert client.get("/ready").json() == {"status": "ready"}
    finally:
        engine.dispose()
    return url


@pytest.fixture(scope="session")
def settings(pg_url):
    return Settings(pg_url, origins=("http://localhost:3000",))


@pytest.fixture(scope="module")
def client(settings):
    with TestClient(create_app(settings), raise_server_exceptions=False) as http:
        assert http.get("/ready").json() == {"status": "ready"}
        yield http


@pytest.fixture
def connection_engine(pg_url):
    engine = engine_for(pg_url)
    try:
        yield engine
    finally:
        engine.dispose()
