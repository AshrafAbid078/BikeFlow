"""Read backend settings and fail closed when choosing an integration database."""

import os
import re
import socket
from dataclasses import dataclass, field
from ipaddress import ip_address
from pathlib import Path
from urllib.parse import urlsplit

from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError

ROOT = Path(__file__).resolve().parents[2]
TEST_NAME = re.compile(r"bikeflow_test(?:_[a-zA-Z0-9]+)?")
ROUTING_ENV = (
    "PGHOST",
    "PGHOSTADDR",
    "PGPORT",
    "PGDATABASE",
    "PGUSER",
    "PGSERVICE",
    "PGSERVICEFILE",
    "PGOPTIONS",
)
POSTGRES_SCHEMES = {"postgres", "postgresql", "postgresql+psycopg"}


def database_url(value: str | None) -> URL:
    try:
        if (
            not value
            or value.strip() != value
            or any(ord(character) < 32 for character in value)
        ):
            raise ValueError
        parts = urlsplit(value)
        if (
            parts.scheme not in POSTGRES_SCHEMES
            or parts.fragment
            or parts.netloc.count("@") != 1
            or parts.port == 0
            or (parts.port is None and parts.netloc.endswith(":"))
        ):
            raise ValueError
        url = make_url(value)
        if (
            not url.host
            or url.host.lower() != parts.hostname
            or not url.username
            or not url.database
            or not re.fullmatch(r"[\w-]+", url.database, re.ASCII)
            or any(
                key in url.query
                for key in ("host", "hostaddr", "port", "service", "dbname", "user")
            )
        ):
            raise ValueError
    except (ArgumentError, ValueError):
        raise ValueError(
            "A single PostgreSQL host, user and database are required."
        ) from None
    return url.set(drivername="postgresql+psycopg", port=url.port or 5432)


def loopback_host(host: str) -> str:
    if host.lower() in {"localhost", "localhost."}:
        # Pin the destination instead of allowing name resolution to redirect the test connection.
        return "127.0.0.1"
    address = ip_address(host)
    if not address.is_loopback:
        raise ValueError
    return str(address)


def test_database_url(test_value: str | None, app_value: str | None) -> URL:
    try:
        test = database_url(test_value)
        if (
            not TEST_NAME.fullmatch(test.database or "")
            or test.query
            or not test.password
            or any(os.environ.get(key) for key in ROUTING_ENV)
        ):
            raise ValueError
        host = loopback_host(test.host or "")
        if app_value is not None:
            app = database_url(app_value)
            if app.database == test.database and app.port == test.port:
                addresses = socket.getaddrinfo(
                    app.host, app.port, type=socket.SOCK_STREAM
                )
                # Treat all loopback aliases on this port as the same server.
                if not addresses or any(
                    ip_address(entry[4][0]).is_loopback for entry in addresses
                ):
                    raise ValueError
    except (ValueError, OSError):
        raise ValueError(
            "TEST_DATABASE_URL must identify a separate loopback test database with explicit credentials."
        ) from None
    return test.set(host=host)


def configured_origins(value: str) -> tuple[str, ...]:
    origins = tuple(item.strip() for item in value.split(",") if item.strip())
    for origin in origins:
        parts = urlsplit(origin)
        if (
            parts.scheme not in {"http", "https"}
            or not parts.hostname
            or parts.username
            or parts.path
            or parts.query
            or parts.fragment
            or "*" in origin
        ):
            raise ValueError("CORS_ORIGINS must contain exact HTTP or HTTPS origins.")
        _ = parts.port
    return origins


@dataclass(frozen=True)
class Settings:
    database: str | URL | None = field(repr=False)
    artifacts: Path = ROOT / "artifacts"
    data: Path = ROOT / "data/raw/hour.csv"
    origins: tuple[str, ...] = ()

    @classmethod
    def from_environment(cls) -> "Settings":
        return cls(
            os.getenv("DATABASE_URL"),
            Path(os.environ.get("ARTIFACT_DIR", ROOT / "artifacts")),
            Path(os.environ.get("DATA_PATH", ROOT / "data/raw/hour.csv")),
            configured_origins(os.getenv("CORS_ORIGINS", "")),
        )
