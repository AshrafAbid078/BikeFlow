"""Regression checks for local integration isolation."""

import json
import os
import socket
import sys

import pytest

from scripts import integration


def test_browser_environment_excludes_backend_settings(monkeypatch):
    private = {
        "DATABASE_URL",
        "TEST_DATABASE_URL",
        "PGPASSWORD",
        "PGSERVICEFILE",
        "BIKEFLOW_TEST_PG_MARKER",
        "CORS_ORIGINS",
        "ARTIFACT_DIR",
        "DATA_PATH",
    }
    for key in private:
        monkeypatch.setenv(key, "private")
    monkeypatch.setenv("BIKEFLOW_BROWSER_CHANNEL", "msedge")
    env = integration.frontend_environment()
    assert private.isdisjoint(env)
    assert env["BIKEFLOW_BROWSER_CHANNEL"] == "msedge"
    assert all(key in os.environ for key in private)


def test_occupied_port_blocks_integration():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        with pytest.raises(RuntimeError, match="unavailable"):
            integration.require_free_port(listener.getsockname()[1])


def test_cleanup_failure_invalidates_passed_report(monkeypatch, tmp_path):
    report = tmp_path / "result.json"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "integration",
            "latency",
            "--pg-bin",
            str(tmp_path),
            "--report",
            str(report),
        ],
    )

    def fail_after_measurement(args, target, result):
        result["passed"] = True
        raise RuntimeError("cleanup failed")

    # Simulate a late failure without starting a database or waiting for the latency run.
    monkeypatch.setattr(integration, "run_integration", fail_after_measurement)
    assert integration.main() == 1
    assert json.loads(report.read_text())["passed"] is False
