"""Apply the current Alembic revision to an explicitly selected database."""

import argparse
import os
import sys
from ipaddress import ip_address

from alembic import command
from sqlalchemy import text
from sqlalchemy.engine import URL, Connection
from sqlalchemy.exc import SQLAlchemyError

from backend.app.config import TEST_NAME, database_url, test_database_url
from backend.app.db import alembic_config, engine_for


def verify_test_connection(connection: Connection, url: URL) -> None:
    identity = connection.execute(
        text("""
        SELECT current_database(), current_user, host(inet_server_addr()),
               rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls,
               EXISTS (SELECT 1 FROM pg_auth_members WHERE member = pg_roles.oid),
               EXISTS (SELECT 1 FROM pg_database
                       WHERE datname <> current_database() AND datallowconn
                         AND has_database_privilege(datname, 'CONNECT'))
        FROM pg_roles WHERE rolname = current_user
    """)
    ).one()
    database, role, address, elevated, member, other_access = identity
    if (
        database != url.database
        or not TEST_NAME.fullmatch(database)
        or role != url.username
        or not address
        or not ip_address(address).is_loopback
        or elevated
        or member
        or other_access
    ):
        raise ValueError(
            "The test connection requires a local role restricted to the dedicated database."
        )


def upgrade(url: URL, *, test: bool = False) -> None:
    engine = engine_for(url)
    try:
        with engine.begin() as connection:
            if test:
                verify_test_connection(connection, url)
            config = alembic_config()
            config.attributes["connection"] = connection
            command.upgrade(config, "head")
    finally:
        engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--test", action="store_true", help="Require the guarded TEST_DATABASE_URL."
    )
    args = parser.parse_args()
    try:
        app = os.getenv("DATABASE_URL")
        url = (
            test_database_url(os.getenv("TEST_DATABASE_URL"), app)
            if args.test
            else database_url(app)
        )
        upgrade(url, test=args.test)
    except (ValueError, SQLAlchemyError):
        print(
            "Migration failed. Check the selected PostgreSQL database, permissions and revision.",
            file=sys.stderr,
        )
        return 1
    print("Database is at the current migration revision.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
