"""Run the Phase 4 suite in a disposable, loopback-only PostgreSQL cluster."""

import argparse
import os
import secrets
import shutil
import socket
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from backend.app.config import ROOT, test_database_url

ADMIN = "bikeflow_test_admin"
TEST_ROLE = "bikeflow_test_role"


def unused_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


@dataclass(frozen=True)
class NativePostgres:
    bin_path: Path
    root: Path
    port: int

    @property
    def data(self) -> Path:
        return self.root / "data"

    def command(
        self, name: str, *args: str, password: str | None = None, sql: str | None = None
    ) -> None:
        executable = self.bin_path / (f"{name}.exe" if os.name == "nt" else name)
        env = {
            key: value
            for key, value in os.environ.items()
            if not key.upper().startswith("PG")
        }
        if password is not None:
            env["PGPASSWORD"] = password
        # pg_ctl on Windows can leave a captured stdout pipe open in the server process.
        with (self.root / f"{name}.log").open("ab") as log:
            result = subprocess.run(
                [str(executable), *args],
                input=sql,
                text=True,
                env=env,
                stdin=subprocess.DEVNULL if sql is None else None,
                stdout=log,
                stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
                timeout=60,
                check=False,
            )
        if result.returncode:
            for log_name in (f"{name}.log", "server.log"):
                log_path = self.root / log_name
                if log_path.exists():
                    for line in log_path.read_text(errors="replace").splitlines()[-12:]:
                        if "password" not in line.lower():
                            print(line, file=sys.stderr)
            raise RuntimeError(
                f"Native {name} failed with exit code {result.returncode}."
            )

    def start(self) -> None:
        self.command(
            "pg_ctl",
            "-D",
            str(self.data),
            "-l",
            str(self.root / "server.log"),
            "-o",
            f"-h 127.0.0.1 -p {self.port}"
            + (f" -k {self.root}" if os.name != "nt" else ""),
            "-w",
            "-t",
            "30",
            "start",
        )

    def stop(self) -> None:
        if (self.data / "postmaster.pid").exists():
            self.command(
                "pg_ctl", "-D", str(self.data), "-m", "fast", "-w", "-t", "30", "stop"
            )

    def prepare(self) -> str:
        admin_password, test_password = secrets.token_hex(24), secrets.token_hex(24)
        if os.getenv("GITHUB_ACTIONS"):
            print(f"::add-mask::{admin_password}", flush=True)
            print(f"::add-mask::{test_password}", flush=True)
        test_name = f"bikeflow_test_{uuid4().hex[:12]}"
        pwfile = self.root / "init-password"
        with pwfile.open("x", encoding="ascii") as stream:
            pwfile.chmod(0o600)
            stream.write(admin_password + "\n")
        try:
            self.command(
                "initdb",
                "-D",
                str(self.data),
                "-U",
                ADMIN,
                "--auth=scram-sha-256",
                f"--pwfile={pwfile}",
                "--locale=C",
                "--encoding=UTF8",
            )
        finally:
            pwfile.unlink(missing_ok=True)
        self.start()
        # Identifiers and password are generated here from fixed prefixes and hexadecimal characters.
        self.command(
            "psql",
            "-X",
            "-w",
            "-h",
            "127.0.0.1",
            "-p",
            str(self.port),
            "-U",
            ADMIN,
            "-d",
            "postgres",
            "-v",
            "ON_ERROR_STOP=1",
            password=admin_password,
            sql=(
                f"CREATE ROLE {TEST_ROLE} LOGIN PASSWORD '{test_password}' NOSUPERUSER NOCREATEDB NOCREATEROLE;\n"
                f"CREATE DATABASE {test_name} OWNER {TEST_ROLE};\n"
                f"REVOKE CONNECT ON DATABASE postgres, template1, {test_name} FROM PUBLIC;\n"
            ),
        )
        return f"postgresql+psycopg://{TEST_ROLE}:{test_password}@127.0.0.1:{self.port}/{test_name}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pg-bin",
        type=Path,
        help="Directory containing native initdb, pg_ctl and psql.",
    )
    parser.add_argument(
        "pytest_args", nargs=argparse.REMAINDER, help="Optional arguments after --."
    )
    args = parser.parse_args()
    pg_ctl = shutil.which("pg_ctl")
    bin_path = args.pg_bin or (Path(pg_ctl).parent if pg_ctl else None)
    if bin_path is None:
        parser.error("Provide --pg-bin or put native PostgreSQL on PATH.")
    bin_path = bin_path.resolve()
    extra = args.pytest_args[1:] if args.pytest_args[:1] == ["--"] else args.pytest_args
    with TemporaryDirectory(prefix="bikeflow-pg-tests-") as temp:
        cluster = NativePostgres(bin_path, Path(temp).resolve(), unused_port())
        try:
            url = cluster.prepare()
            test_database_url(url, os.getenv("DATABASE_URL"))
            marker = secrets.token_hex(24)
            (cluster.root / "runner-marker").write_text(marker, encoding="ascii")
            env = {
                **os.environ,
                "TEST_DATABASE_URL": url,
                "BIKEFLOW_TEST_PG_BIN": str(bin_path),
                "BIKEFLOW_TEST_PG_ROOT": str(cluster.root),
                "BIKEFLOW_TEST_PG_PORT": str(cluster.port),
                "BIKEFLOW_TEST_PG_MARKER": marker,
            }
            return subprocess.call(
                [
                    sys.executable,
                    "-m",
                    "pytest",
                    "-q",
                    "-W",
                    "error::DeprecationWarning",
                    "tests",
                    "backend/tests",
                    *extra,
                ],
                cwd=ROOT,
                env=env,
            )
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
            print(
                f"Native database test setup failed ({type(error).__name__}).",
                file=sys.stderr,
            )
            return 1
        finally:
            cluster.stop()


if __name__ == "__main__":
    raise SystemExit(main())
