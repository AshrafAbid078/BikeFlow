"""Reject unsafe integration configuration before connecting to PostgreSQL."""

import socket

import pytest

from backend.app.config import ROUTING_ENV, configured_origins
from backend.app.config import test_database_url as guarded_url

TEST = "postgresql://probe:password@localhost:55432/bikeflow_test_job1"


@pytest.fixture(autouse=True)
def clean_pg_environment(monkeypatch):
    for key in ROUTING_ENV:
        monkeypatch.delenv(key, raising=False)


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "sqlite:///bikeflow_test",
        "postgresql://probe:password@db.example.com/bikeflow_test",
        "postgresql://probe:password@127.0.0.1/bikeflow",
        "postgresql://probe@localhost/bikeflow_test",
        "postgresql://probe:password@localhost/bikeflow_test_",
        "postgresql://probe:password@localhost/bikeflow_test_job-1",
        "postgresql://probe:password@localhost/bikeflow_test?hostaddr=192.0.2.20",
        "postgresql://probe:password@localhost/bikeflow_test?service=other",
        "postgresql://probe:password@localhost/bikeflow_test?host=127.0.0.1&host=remote.example.com",
        "postgresql://probe:password@localhost:abc/bikeflow_test",
        "postgresql://probe:password@:5432/bikeflow_test",
        "postgresql://probe:password@127.0.0.1:0/bikeflow_test",
        "postgresql://probe:password@localhost:/bikeflow_test",
        "postgresql://probe:password@127.0.0.1,example.com/bikeflow_test",
        "postgresql://probe:password@127.0.0.1/bikeflow_test#ab",
        "postgresql://probe:password@127.0.0.1/bikeflow_test/other",
    ],
)
def test_unsafe_test_settings_fail_closed(value):
    with pytest.raises(ValueError, match="TEST_DATABASE_URL"):
        guarded_url(value, "postgresql://demo:password@localhost/bikeflow")


def test_test_url_never_falls_back_and_pins_loopback(monkeypatch):
    with pytest.raises(ValueError, match="TEST_DATABASE_URL"):
        guarded_url(None, TEST)
    resolved = guarded_url(TEST, "postgres://demo:password@localhost:55432/bikeflow")
    assert (resolved.host, resolved.port, resolved.database, resolved.drivername) == (
        "127.0.0.1",
        55432,
        "bikeflow_test_job1",
        "postgresql+psycopg",
    )
    assert (
        guarded_url("postgresql://probe:password@[::1]/bikeflow_test", None).host
        == "::1"
    )
    monkeypatch.setenv("PGHOSTADDR", "192.0.2.20")
    with pytest.raises(ValueError, match="TEST_DATABASE_URL"):
        guarded_url(TEST, None)


@pytest.mark.parametrize(
    "host", ["localhost", "127.0.0.1", "[::1]", "other-local-alias"]
)
def test_equivalent_application_destinations_are_rejected(monkeypatch, host):
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *a, **kw: [(None, None, None, "", ("127.0.0.1", 55432))],
    )
    same_database = f"postgresql://demo:password@{host}:55432/bikeflow_test_job1"
    with pytest.raises(ValueError, match="TEST_DATABASE_URL"):
        guarded_url(TEST, same_database)


def test_exact_cors_origins():
    assert configured_origins("http://localhost:3000, https://demo.example.com") == (
        "http://localhost:3000",
        "https://demo.example.com",
    )
    for value in (
        "*",
        "https://*.example.com",
        "https://a.example.com/path",
        "https://a.example.com:bad",
    ):
        with pytest.raises(ValueError):
            configured_origins(value)
