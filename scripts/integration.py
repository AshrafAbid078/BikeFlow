"""Run browser smoke or the measured latency protocol on a private native cluster."""

import argparse
import http.client
import json
import os
import platform
import shutil
import socket
import statistics
import subprocess
import sys
import time
from contextlib import closing
from datetime import UTC, datetime
from importlib.metadata import version
from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory

from backend.app.config import ROOT, test_database_url
from backend.app.migrate import upgrade
from scripts.test_backend import NativePostgres, unused_port


def frontend_environment() -> dict[str, str]:
    """Keep backend settings out of both Next.js and the browser test runner."""
    private = {
        "DATABASE_URL",
        "TEST_DATABASE_URL",
        "DATA_PATH",
        "ARTIFACT_DIR",
        "CORS_ORIGINS",
    }
    return {
        key: value
        for key, value in os.environ.items()
        if key.upper() not in private
        and not key.upper().startswith(("PG", "BIKEFLOW_TEST_"))
    }


def require_free_port(port: int) -> None:
    # Never send the smoke journey to an already running local demo.
    with socket.socket() as probe:
        try:
            probe.bind(("127.0.0.1", port))
        except OSError as error:
            raise RuntimeError(f"Integration port {port} is unavailable.") from error


def get_json(connection, method, path, body=None):
    payload = json.dumps(body) if body is not None else None
    headers = {"Content-Type": "application/json"} if body is not None else {}
    connection.request(method, path, payload, headers)
    response = connection.getresponse()
    data = json.loads(response.read())
    return response.status, data


def latency(port, report):
    if os.environ.get("CI"):
        raise ValueError(
            "The local latency gate must be measured on the local workstation."
        )
    with closing(http.client.HTTPConnection("127.0.0.1", port, timeout=15)) as client:
        _, models = get_json(client, "GET", "/api/v1/models")
        hours = []
        for day in range(1, 32):
            _, eligible = get_json(
                client,
                "GET",
                f"/api/v1/forecast/eligible?date=2012-12-{day:02}&page_size=24",
            )
            hours.extend(eligible["items"])
            if len(hours) >= 110:
                break
        if len(hours) < 110 or len(set(hours[:110])) != 110:
            raise ValueError("Insufficient distinct eligible hours.")
        _, history = get_json(client, "GET", "/api/v1/forecasts")
        if history["total"]:
            raise ValueError("Latency requires empty forecast storage.")
        report.update(
            {
                "timestamp": datetime.now(UTC).isoformat(),
                "os": platform.platform(),
                "cpu": platform.processor(),
                "python": platform.python_version(),
                "model_version": models["active_version"],
                "worker_count": 1,
                "reload": False,
                "pacing_seconds": 2.1,
                "client": "http.client.HTTPConnection",
                "versions": {
                    name: version(name)
                    for name in (
                        "fastapi",
                        "sqlalchemy",
                        "psycopg",
                        "uvicorn",
                        "numpy",
                        "pandas",
                        "xgboost-cpu",
                        "shap",
                    )
                },
                "requests": [],
                "failure_count": 0,
            }
        )
        previous = None
        sequence = [("warmup", hour, 201) for hour in hours[:10]]
        sequence += [("new", hour, 201) for hour in hours[10:110]]
        sequence += [("repeat", hour, 200) for hour in hours[10:110]]
        saved = {}
        starts = []
        for index, (group, hour, expected) in enumerate(sequence):
            if previous is not None:
                time.sleep(max(0, previous + 2.1 - time.perf_counter()))
            started = time.perf_counter()
            previous = started
            starts.append(started)
            status, result = get_json(
                client, "POST", "/api/v1/forecasts", {"target_timestamp": hour}
            )
            duration = (time.perf_counter() - started) * 1000
            explanation = result.get("explanation", {}).get("status")
            valid = status == expected and explanation == "available"
            if group == "new":
                saved[hour] = result
            if group == "repeat":
                valid = valid and result == saved[hour]
            report["requests"].append(
                {
                    "group": group,
                    "hour": hour,
                    "status": status,
                    "duration_ms": duration,
                    "explanation": explanation,
                    "valid": valid,
                }
            )
            if not valid:
                report["failure_count"] += 1
                raise ValueError("A measured request failed the latency protocol.")
            if (index + 1) % 25 == 0:
                print(f"Latency progress {index + 1}/210", flush=True)
        report["minimum_start_spacing_seconds"] = min(
            b - a for a, b in pairwise(starts)
        )
        if report["minimum_start_spacing_seconds"] < report["pacing_seconds"]:
            raise ValueError("Request spacing violated the latency protocol.")
        for group in ("new", "repeat"):
            values = sorted(
                item["duration_ms"]
                for item in report["requests"]
                if item["group"] == group
            )
            report[group] = {
                "count": len(values),
                "median_ms": statistics.median(values),
                "p95_ms": values[94],
                "maximum_ms": max(values),
            }
        report["passed"] = report["new"]["p95_ms"] < 1000
        if not report["passed"]:
            raise ValueError("New forecast p95 exceeded the acceptance bound.")


def run_integration(args, target, report):
    if args.mode == "smoke":
        require_free_port(8010)
        require_free_port(3010)
    # CI keeps every cluster under its checkout and runs as an unprivileged runner user.
    with TemporaryDirectory(
        prefix="bikeflow-integration-", dir=ROOT if os.getenv("CI") else None
    ) as temp:
        work = Path(temp)
        cluster = NativePostgres(args.pg_bin.resolve(), work, unused_port())
        processes = []
        handles = []
        try:
            url = cluster.prepare()
            report["postgresql"] = (cluster.data / "PG_VERSION").read_text().strip()
            guarded = test_database_url(url, os.getenv("DATABASE_URL"))
            upgrade(guarded, test=True)
            port = unused_port() if args.mode == "latency" else 8010
            env = {
                **os.environ,
                "DATABASE_URL": url,
                "CORS_ORIGINS": "http://127.0.0.1:3010",
            }
            log = (work / "api.log").open("wb")
            handles.append(log)
            processes.append(
                subprocess.Popen(
                    [
                        sys.executable,
                        "-m",
                        "uvicorn",
                        "backend.app.main:app",
                        "--host",
                        "127.0.0.1",
                        "--port",
                        str(port),
                        "--workers",
                        "1",
                        "--no-access-log",
                        "--no-proxy-headers",
                    ],
                    cwd=ROOT,
                    env=env,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                )
            )
            deadline = time.monotonic() + 40
            while time.monotonic() < deadline:
                if processes[0].poll() is not None:
                    raise RuntimeError("The integration API exited during startup.")
                try:
                    with closing(
                        http.client.HTTPConnection("127.0.0.1", port, timeout=2)
                    ) as client:
                        if get_json(client, "GET", "/ready")[0] == 200:
                            break
                except OSError:
                    pass
                time.sleep(0.2)
            else:
                raise RuntimeError("API readiness failed.")
            if args.mode == "latency":
                latency(port, report)
            else:
                node = shutil.which("node")
                if not node:
                    raise RuntimeError("Node.js is required.")
                browser_env = frontend_environment()
                log = (work / "frontend.log").open("wb")
                handles.append(log)
                processes.append(
                    subprocess.Popen(
                        [
                            node,
                            "node_modules/next/dist/bin/next",
                            "start",
                            "--hostname",
                            "127.0.0.1",
                            "--port",
                            "3010",
                        ],
                        cwd=ROOT / "frontend",
                        env=browser_env,
                        stdout=log,
                        stderr=subprocess.STDOUT,
                    )
                )
                npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
                if not npm:
                    raise RuntimeError("npm is required.")
                code = subprocess.call(
                    [npm, "run", "smoke"], cwd=ROOT / "frontend", env=browser_env
                )
                if code or any(process.poll() is not None for process in processes):
                    raise RuntimeError("Browser smoke failed.")
                report["passed"] = True
        finally:
            for process in reversed(processes):
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=20)
            for handle in handles:
                handle.close()
            if not report["passed"]:
                for name in ("api", "frontend"):
                    log_path = work / f"{name}.log"
                    if log_path.exists():
                        content = log_path.read_text(errors="replace")
                        if "url" in locals():
                            content = content.replace(url, "[database URL]")
                            content = content.replace(
                                guarded.password or "<unset>", "[credential]"
                            )
                        (target.parent / f"{args.mode}-{name}.log").write_text(
                            content, encoding="utf-8"
                        )
            cluster.stop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("smoke", "latency"))
    parser.add_argument("--pg-bin", type=Path, required=True)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    target = args.report or ROOT / "artifacts/integration" / f"{args.mode}.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    report = {"mode": args.mode, "passed": False}
    try:
        run_integration(args, target, report)
    except (
        OSError,
        ValueError,
        RuntimeError,
        http.client.HTTPException,
        subprocess.SubprocessError,
    ) as error:
        report["passed"] = False
        report["error_kind"] = type(error).__name__
        print(f"Integration failed ({type(error).__name__}).", file=sys.stderr)
    target.write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    print(f"Saved {args.mode} evidence to {target}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
