"""Integrity checks for the approved freeze and trusted serving bundles."""

from hashlib import sha256
from importlib.metadata import version
from io import BytesIO
import json
from pathlib import Path
import re

import joblib

from ml.data import COLUMNS, verify_hour_csv
from ml.explain import ServingModel
from ml.features import feature_specification
from ml.models import MODEL_ORDER, SEED, preprocessing_specification, trial_configurations
from ml.selection import environment_versions
from ml.splits import split_specification

SCHEMA_VERSION = 1
MODEL_PATH = "model/model.joblib"
MANIFEST_PATH = "model/manifest.json"
PHASE2_REPORTS = frozenset({
    "scoring_index.csv", "trials.json", "validation_metrics.json", "validation_predictions.csv",
})


def digest(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def json_data(path: Path) -> dict:
    return json.loads(path.read_bytes())


def sha256_matches(expected: str, actual: str, label: str) -> None:
    if actual != expected:
        raise ValueError(f"{label} SHA-256 mismatch")


def version_id(data_hash: str, selection_hash: str, model_hash: str) -> str:
    hashes = (data_hash, selection_hash, model_hash)
    if not all(re.fullmatch(r"[0-9a-f]{64}", item) for item in hashes):
        raise ValueError("Version inputs must be full lowercase SHA-256 digests")
    identifier = sha256("".join(hashes).encode("ascii")).hexdigest()[:12]
    return f"bf-v1-{identifier}"


def verify_freeze(reports: Path, data_path: Path, expected: str, source_root: Path) -> dict:
    selection_path = reports / "selection.json"
    sha256_matches(expected, digest(selection_path), "Approved selection")
    frozen = json_data(selection_path)
    checks = {
        "schema_version": SCHEMA_VERSION,
        "environment": environment_versions(),
        "seed": SEED,
        "estimator_threads": 1,
        "features": feature_specification(),
        "splits": split_specification(),
        "model_order": list(MODEL_ORDER),
        "preprocessing": preprocessing_specification(),
    }
    for field, value in checks.items():
        if frozen.get(field) != value:
            raise ValueError(f"Approved selection {field} differs from the current reference setup")
    if frozen["champion"] not in MODEL_ORDER:
        raise ValueError("Invalid frozen champion")
    for name, configurations in trial_configurations().items():
        item = frozen["tuned"][name]
        if item["trial"] < 1 or item["trial"] > len(configurations):
            raise ValueError(f"Invalid frozen trial number for {name}")
        if configurations[item["trial"] - 1] != item["settings"]:
            raise ValueError(f"Invalid frozen configuration for {name}")
    if set(frozen["files"]) != PHASE2_REPORTS:
        raise ValueError("Approved selection has an incomplete Phase 2 report list")
    for name, checksum in frozen["files"].items():
        sha256_matches(checksum, digest(reports / name), name)
    for item in frozen["source"]["files"]:
        sha256_matches(item["sha256"], digest(source_root / item["path"]), item["path"])
    sha256_matches(frozen["data_sha256"], verify_hour_csv(data_path.read_bytes()), "Frozen dataset")
    return frozen


def runtime_versions() -> dict:
    return {
        **environment_versions(),
        **{name: version(name) for name in ("shap", "slicer", "tqdm", "cloudpickle", "packaging")},
    }


def pack_model(serving: ServingModel) -> bytes:
    target = BytesIO()
    joblib.dump(serving, target, compress=3)
    return target.getvalue()


def verify_bundle(root: Path, data_path: Path) -> dict:
    manifest = json_data(root / MANIFEST_PATH)
    if manifest["schema_version"] != SCHEMA_VERSION:
        raise ValueError("Unsupported serving manifest version")
    if manifest["environment"] != runtime_versions():
        raise ValueError("Serving bundle dependency versions differ")
    if (manifest["features"] != feature_specification()
        or manifest["data_columns"] != list(COLUMNS)
        or manifest["splits"] != split_specification()):
        raise ValueError("Serving bundle schema or split differs")
    sha256_matches(manifest["data_sha256"], verify_hour_csv(data_path.read_bytes()), "Bundle dataset")
    files = manifest["files"]
    required = {
        MODEL_PATH, "reports/selection.json", "reports/metrics.json", "reports/predictions.csv",
        "reports/global_importance.json", "reports/local_explanations.json", "reports/evaluation_run.json",
        "reports/test_predictions.csv", "reports/test_scoring_index.csv", "reports/data_audit.json",
        "reports/plots/holdout-timeline.png", "reports/plots/holdout-errors.png",
        "reports/plots/global-importance.png", "reports/plots/split-comparison.png",
        *(f"reports/{name}" for name in PHASE2_REPORTS),
    }
    if not required <= set(files) or MANIFEST_PATH in files:
        raise ValueError("Serving manifest payload inventory is incomplete")
    root = root.resolve()
    for name, checksum in files.items():
        path = (root / name).resolve()
        if not path.is_relative_to(root):
            raise ValueError("Serving bundle file is outside the artifact root")
        sha256_matches(checksum, digest(path), name)
    sha256_matches(manifest["selection_sha256"], files["reports/selection.json"], "Manifest selection")
    sha256_matches(manifest["model_sha256"], files[MODEL_PATH], "Manifest model")
    computed_version = version_id(manifest["data_sha256"], manifest["selection_sha256"], manifest["model_sha256"])
    if manifest["version"] != computed_version:
        raise ValueError("Serving bundle version differs from its payload hashes")
    frozen = json_data(root / "reports/selection.json")
    metrics = json_data(root / "reports/metrics.json")
    global_report = json_data(root / "reports/global_importance.json")
    run = json_data(root / "reports/evaluation_run.json")
    if not (manifest["champion"] == frozen["champion"] == metrics["champion"] == global_report["model"]
            and global_report["version"] == manifest["version"]
            and run["status"] == "complete"
            and run["selection_sha256"] == manifest["selection_sha256"]):
        raise ValueError("Serving bundle champion or evaluation audit is inconsistent")
    return manifest


def load_trusted_bundle(root: Path, data_path: Path) -> tuple[dict, ServingModel]:
    """Verify a locally generated bundle before deserializing its single model."""
    manifest = verify_bundle(root, data_path)
    contents = (root / MODEL_PATH).read_bytes()
    sha256_matches(manifest["model_sha256"], sha256(contents).hexdigest(), "Bundle model")
    model = joblib.load(BytesIO(contents))
    if not isinstance(model, ServingModel) or model.model_id != manifest["champion"]:
        raise ValueError("Serialized model does not match the champion manifest")
    return manifest, model
