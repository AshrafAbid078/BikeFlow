"""Startup and recovery against disposable release copies and native PostgreSQL."""

import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path
from tempfile import gettempdir

import httpx2
import joblib
import pytest
from fastapi.testclient import TestClient

from backend.app.config import ROOT
from backend.app.main import create_app
from ml import artifacts, explain
from scripts.test_backend import NativePostgres, unused_port

API = "/api/v1"
FORECASTS = f"{API}/forecasts"


def assert_unavailable(client, path, code):
    response = client.get(path)
    assert response.status_code == 503, response.text
    assert response.json()["error"]["code"] == code
    assert set(response.json()["error"]) == {"code", "message"}


@pytest.mark.parametrize(
    "fault",
    [
        "schema",
        "feature_order",
        "environment",
        "selection_hash",
        "model",
        "report",
        "missing_file",
        "dataset",
    ],
)
def test_bad_release_checked_before_deserialization(
    settings, tmp_path, monkeypatch, fault
):
    copied = tmp_path / "release"
    shutil.copytree(settings.artifacts, copied)
    data = tmp_path / "hour.csv"
    shutil.copyfile(settings.data, data)
    manifest_path = copied / artifacts.MANIFEST_PATH
    manifest = json.loads(manifest_path.read_bytes())
    if fault == "schema":
        manifest["schema_version"] = -1
    elif fault == "feature_order":
        manifest["features"]["columns"].reverse()
    elif fault == "environment":
        manifest["environment"]["python"] = "0.0.0"
    elif fault == "selection_hash":
        manifest["selection_sha256"] = "1" * 64
    elif fault == "model":
        (copied / artifacts.MODEL_PATH).write_bytes(b"corrupt test fixture")
    elif fault == "report":
        (copied / "reports/metrics.json").write_bytes(b"{}")
    elif fault == "missing_file":
        (copied / "reports/global_importance.json").unlink()
    else:
        data.write_bytes(b"corrupt test fixture")
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    copied_settings = replace(settings, artifacts=copied, data=data)

    with monkeypatch.context() as patch:
        calls = []

        def refuse_load(*_args, **_kwargs):
            calls.append(True)
            raise AssertionError("Invalid bundle reached the deserializer")

        patch.setattr(artifacts.joblib, "load", refuse_load)
        with TestClient(create_app(copied_settings)) as client:
            assert client.get("/health").json() == {"status": "ok"}
            assert_unavailable(client, "/ready", "MODEL_UNAVAILABLE")
            assert_unavailable(client, f"{API}/dataset/info", "MODEL_UNAVAILABLE")
        assert not calls

    shutil.copytree(settings.artifacts, copied, dirs_exist_ok=True)
    shutil.copyfile(settings.data, data)
    with TestClient(create_app(copied_settings)) as recovered:
        assert recovered.get("/ready").json() == {"status": "ready"}
        assert (
            recovered.get(f"{API}/models").json()["active_version"]
            == json.loads(manifest_path.read_bytes())["version"]
        )


def test_explanation_failure_keeps_forecast_usable(settings, monkeypatch):
    def fail(*_args, **_kwargs):
        raise ValueError("Test-only explanation failure")

    monkeypatch.setattr(explain.ForecastExplainer, "rows", fail)
    with TestClient(create_app(settings)) as client:
        assert client.get("/ready").status_code == 200
        response = client.post(
            FORECASTS, json={"target_timestamp": "2012-12-23T10:00:00"}
        )
        assert response.status_code == 201, response.text
        saved = response.json()
        assert saved["explanation"] == {
            "status": "unavailable",
            "method": "shap",
            "base_value": None,
            "numerical_adjustment": None,
            "contributions": [],
        }
        detail = f"{FORECASTS}/{saved['forecast_id']}"
        assert client.get(detail).json() == saved
        assert client.get(f"{detail}/actual").status_code == 200


def test_retired_diagnostics_require_their_own_verified_archive(settings, tmp_path):
    current = tmp_path / "current"
    shutil.copytree(settings.artifacts, current)
    manifest, champion = artifacts.load_trusted_bundle(
        settings.artifacts, settings.data
    )
    original_version = manifest["version"]
    archive = tmp_path / "repacked"
    shutil.copytree(settings.artifacts, archive)
    model_path = archive / artifacts.MODEL_PATH
    joblib.dump(champion, model_path, compress=1)
    manifest["model_sha256"] = artifacts.digest(model_path)
    version = artifacts.version_id(
        manifest["data_sha256"], manifest["selection_sha256"], manifest["model_sha256"]
    )
    assert version != original_version
    manifest["version"] = version
    manifest["files"][artifacts.MODEL_PATH] = manifest["model_sha256"]
    for relative in (
        "reports/global_importance.json",
        "reports/local_explanations.json",
    ):
        path = archive / relative
        document = artifacts.json_data(path)
        document["version"] = version
        path.write_text(json.dumps(document), encoding="utf-8")
        manifest["files"][relative] = artifacts.digest(path)
    (archive / artifacts.MANIFEST_PATH).write_text(
        json.dumps(manifest), encoding="utf-8"
    )
    destination = current / "archive" / version
    destination.parent.mkdir()
    archive.rename(destination)
    diagnostics = f"{API}/models/{version}/evaluation"
    with TestClient(create_app(replace(settings, artifacts=destination))) as former:
        assert former.get("/ready").status_code == 200
        expected = former.get(diagnostics).json()
        assert expected["version"] == version
        created = former.post(
            FORECASTS, json={"target_timestamp": "2012-12-29T10:00:00"}
        )
        assert created.status_code == 201, created.text
        snapshot = created.json()

    with TestClient(create_app(replace(settings, artifacts=current))) as active:
        assert active.get(f"{API}/models").json()["active_version"] == original_version
        assert active.get(diagnostics).json() == expected
        (destination / "reports/global_importance.json").write_text(
            "{}", encoding="utf-8"
        )
        assert_unavailable(active, diagnostics, "MODEL_UNAVAILABLE")
        assert (
            active.get(f"{API}/models/{original_version}/evaluation").status_code == 200
        )
        assert active.get(f"{FORECASTS}/{snapshot['forecast_id']}").json() == snapshot


def test_native_database_outage_recovers_without_restarting_api(settings):
    if "BIKEFLOW_TEST_PG_ROOT" not in os.environ:
        pytest.skip("Process outage requires the disposable native runner.")
    root = Path(os.environ["BIKEFLOW_TEST_PG_ROOT"]).resolve()
    assert root.parent == Path(gettempdir()).resolve() and root.name.startswith(
        "bikeflow-pg-tests-"
    )
    assert (root / "runner-marker").read_text(encoding="ascii") == os.environ[
        "BIKEFLOW_TEST_PG_MARKER"
    ]
    port = int(os.environ["BIKEFLOW_TEST_PG_PORT"])
    assert settings.database.port == port
    cluster = NativePostgres(Path(os.environ["BIKEFLOW_TEST_PG_BIN"]), root, port)
    with TestClient(create_app(settings)) as client:
        hour = "2012-12-24T10:00:00"
        first = client.post(FORECASTS, json={"target_timestamp": hour})
        assert first.status_code == 201, first.text
        saved = first.json()
        cluster.stop()
        try:
            assert client.get("/health").json() == {"status": "ok"}
            assert_unavailable(client, "/ready", "DATABASE_UNAVAILABLE")
            assert_unavailable(
                client, f"{FORECASTS}/{saved['forecast_id']}", "DATABASE_UNAVAILABLE"
            )
        finally:
            cluster.start()
        assert client.get("/ready").json() == {"status": "ready"}
        retry = client.post(FORECASTS, json={"target_timestamp": hour})
        assert retry.status_code == 200 and retry.json() == saved


def test_uvicorn_loopback_forecast_round_trip(settings, tmp_path):
    port = unused_port()
    env = {
        **os.environ,
        "DATABASE_URL": settings.database.render_as_string(hide_password=False),
        "ARTIFACT_DIR": str(settings.artifacts),
        "DATA_PATH": str(settings.data),
        "CORS_ORIGINS": "",
    }
    with (tmp_path / "uvicorn.log").open("wb") as log:
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "backend.app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
                "--no-access-log",
                "--no-proxy-headers",
            ],
            cwd=ROOT,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            with httpx2.Client(
                base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=2
            ) as client:
                deadline = time.monotonic() + 20
                while time.monotonic() < deadline and process.poll() is None:
                    try:
                        if client.get("/ready").status_code == 200:
                            break
                    except httpx2.TransportError:
                        pass
                    time.sleep(0.1)
                else:
                    pytest.fail(
                        "The loopback API did not become ready. See the temporary Uvicorn log."
                    )
                response = client.post(
                    FORECASTS, json={"target_timestamp": "2012-12-26T10:00:00"}
                )
                assert response.status_code == 201, response.text
                assert "actual" not in response.json()
                identifier = response.json()["forecast_id"]
                assert client.get(f"{FORECASTS}/{identifier}").json() == response.json()
                assert client.get(f"{FORECASTS}/{identifier}/actual").status_code == 200
                assert (
                    client.get(
                        FORECASTS, params={"start": "2012-12-26", "end": "2012-12-26"}
                    ).json()["total"]
                    == 1
                )
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=15)
    assert "bikeflow_request route=create_forecast status=201" in (
        tmp_path / "uvicorn.log"
    ).read_text(encoding="utf-8")
