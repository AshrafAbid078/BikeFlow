"""Produce or verify the one frozen December comparison and serving bundle."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from ml.artifacts import (
    MANIFEST_PATH, MODEL_PATH, SCHEMA_VERSION, digest, json_data, load_trusted_bundle,
    pack_model, runtime_versions, verify_freeze, version_id,
)
from ml.data import COLUMNS
from ml.evaluation import evaluate_holdout, inclusive_ranges, load_holdout, refit_frozen
from ml.explain import ATOL, RTOL, ForecastExplainer, forecast_row, serving_model
from ml.features import FEATURE_NAMES, features_for_hour
from ml.models import MODEL_ORDER, fitted_parameters
from ml.report_checks import audit_saved_reports
from ml.selection import read_selection_data
from ml.splits import eligibility, score_index
from scripts.prepare_data import DEFAULT_DATA, write_atomic
from scripts.select_models import ROOT, save_json, source_identity

RUN_PATH = "reports/evaluation_run.json"
EXTRA_SOURCE = (
    "ml/artifacts.py", "ml/evaluation.py", "ml/explain.py", "ml/plots.py", "ml/report_checks.py",
    "requirements-shap.txt", "scripts/final_evaluation.py",
)


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def claim_evaluation(path: Path, frozen_hash: str) -> dict:
    """Claim the holdout before opening it. The record persists after errors."""
    record = {"status": "started", "selection_sha256": frozen_hash, "started_at": utc_timestamp()}
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(record, handle, indent=2)
        handle.write("\n")
    return record


def validation_explanations(frozen, data, fit_features, models) -> tuple:
    champion = frozen["champion"]
    serving = serving_model(champion, models[champion], fit_features)
    start = pd.Timestamp(frozen["splits"]["partitions"]["validation"]["start"])
    end = pd.Timestamp(frozen["splits"]["partitions"]["validation"]["end_exclusive"])
    index = score_index(eligibility(data.grid), start, end)
    if index.coverage != {k: v for k, v in frozen["validation"]["coverage"].items() if k != "split"}:
        raise ValueError("Refit explanation reference differs from frozen validation coverage")
    reference = data.features.loc[index.timestamps]
    raw = serving.raw(reference)
    explanations = ForecastExplainer(serving).rows(reference, raw)
    global_report = {
        "model": champion, "reference": inclusive_ranges()["validation"],
        "method": explanations.method, "reference_eligible_hours": len(reference),
        "max_abs_numerical_adjustment": float(np.abs(explanations.numerical).max()),
        "importance": explanations.importance(),
    }

    examples = []
    for i in sorted({0, len(reference) // 2, len(reference) - 1}):
        time = reference.index[i]
        single = features_for_hour(data.grid, time)
        np.testing.assert_allclose(single, reference.iloc[[i]], atol=ATOL, rtol=RTOL, equal_nan=True)
        expected = float(raw[i])
        np.testing.assert_allclose(serving.raw(single), [expected], atol=ATOL, rtol=RTOL)
        prediction = max(0.0, expected)
        examples.append({
            "target_timestamp": time.isoformat(),
            "features": {name: None if pd.isna(reference.iloc[i][name]) else float(reference.iloc[i][name])
                         for name in FEATURE_NAMES},
            "raw_prediction": expected, "prediction": prediction,
            "clip_adjustment": prediction - expected,
            "explanation": explanations.for_row(i),
        })
    return serving, global_report, {"model": champion, "split": "validation", "examples": examples}


def run_final(root: Path, data_path: Path, approved_sha: str) -> dict:
    reports = root / "reports"
    if (root / RUN_PATH).exists() or (root / MANIFEST_PATH).exists():
        raise ValueError("December evaluation is already recorded. Use verify for the saved reports.")
    frozen = verify_freeze(reports, data_path, approved_sha, ROOT)
    versions = runtime_versions()
    source = source_identity()
    source["files"] = sorted(
        [*source["files"], *({"path": p, "sha256": digest(ROOT / p)} for p in EXTRA_SOURCE)],
        key=lambda item: item["path"],
    )
    with threadpool_limits(limits=1):
        print("Freeze and pinned reference environment verified. Refitting through November.", flush=True)
        refit, fit_features, models = refit_frozen(data_path, frozen)
        serving, importance, examples = validation_explanations(frozen, refit, fit_features, models)
        model_bytes = pack_model(serving)
        model_hash = sha256(model_bytes).hexdigest()
        bundle_version = version_id(frozen["data_sha256"], approved_sha, model_hash)
        final_parameters = fitted_parameters(frozen["champion"], serving.estimator)
        if any(digest(ROOT / item["path"]) != item["sha256"] for item in source["files"]):
            raise ValueError("Source files changed during the refit")
        print(f"Checked {importance['reference_eligible_hours']} validation explanations. Opening December once.",
              flush=True)
        run = claim_evaluation(root / RUN_PATH, approved_sha)
        grid, common, features = load_holdout(data_path)
        test, segments, predictions = evaluate_holdout(
            grid, common, features, models, frozen["scoring"]["demand_cutoffs"],
        )

    csv_format = {"index": False, "lineterminator": "\n", "date_format": "%Y-%m-%dT%H:%M:%S"}
    test_csv = predictions.to_csv(**csv_format).encode()
    write_atomic(reports / "test_predictions.csv", test_csv)
    test_index = pd.DataFrame({"target_timestamp": common.timestamps})
    write_atomic(reports / "test_scoring_index.csv", test_index.to_csv(**csv_format).encode())
    approved_csv = (reports / "validation_predictions.csv").read_bytes()
    if approved_csv.split(b"\n", 1)[0] != test_csv.split(b"\n", 1)[0]:
        raise ValueError("Validation and test prediction CSV headers differ")
    write_atomic(reports / "predictions.csv", approved_csv + test_csv.split(b"\n", 1)[1])

    validation = json_data(reports / "validation_metrics.json")
    metrics = {
        "champion": frozen["champion"], "refit_rows": len(fit_features), **inclusive_ranges(),
        "peak_cutoff": frozen["scoring"]["peak_cutoff"],
        "demand_cutoffs": frozen["scoring"]["demand_cutoffs"],
        "coverage": [validation["coverage"], {"split": "test", **common.coverage}],
        "benchmarks": [*validation["benchmarks"], *test],
        "segments": {"validation": validation["segments"], "test": segments},
    }
    save_json(reports / "metrics.json", metrics)
    importance["version"] = examples["version"] = bundle_version
    save_json(reports / "global_importance.json", importance)
    save_json(reports / "local_explanations.json", examples)
    write_atomic(root / MODEL_PATH, model_bytes)

    from ml.plots import save_plots

    plotted = pd.read_csv(reports / "predictions.csv", float_precision="round_trip")
    plot_names = save_plots(reports / "plots", plotted, metrics, importance)
    audit_saved_reports(reports, data_path)
    save_json(root / RUN_PATH, {
        **run, "status": "complete", "completed_at": utc_timestamp(), "candidate_order": list(MODEL_ORDER),
        "test_hours": len(common.timestamps), "test_predictions": len(predictions),
    })
    files = [
        MODEL_PATH, RUN_PATH, *(f"reports/{name}" for name in frozen["files"]),
        "reports/selection.json", "reports/data_audit.json",
        "reports/metrics.json", "reports/predictions.csv", "reports/test_predictions.csv",
        "reports/test_scoring_index.csv", "reports/global_importance.json", "reports/local_explanations.json",
        *(f"reports/plots/{name}" for name in plot_names),
    ]
    manifest = {
        "schema_version": SCHEMA_VERSION, "version": bundle_version,
        "champion": frozen["champion"], "params": final_parameters, "seed": frozen["seed"],
        "preprocessing": frozen["preprocessing"], "features": frozen["features"], "splits": frozen["splits"],
        "data_columns": list(COLUMNS), "environment": versions, "created_at": utc_timestamp(),
        "data_sha256": frozen["data_sha256"], "selection_sha256": approved_sha, "model_sha256": model_hash,
        "source": source, "files": {name: digest(root / name) for name in sorted(files)},
    }
    save_json(root / MANIFEST_PATH, manifest)
    return verify_saved(root, data_path, audit=False)


def verify_saved(root: Path, data_path: Path, *, audit: bool = True) -> dict:
    with threadpool_limits(limits=1):
        manifest, model = load_trusted_bundle(root, data_path)
        reports = root / "reports"
        if audit:
            audit_saved_reports(reports, data_path)
        examples = json_data(reports / "local_explanations.json")
        refit = read_selection_data(data_path)
        explainer = ForecastExplainer(model)
        for example in examples["examples"]:
            features = features_for_hour(refit.grid, pd.Timestamp(example["target_timestamp"]))
            values = [float("nan") if example["features"][name] is None else example["features"][name]
                      for name in FEATURE_NAMES]
            np.testing.assert_allclose(features.iloc[0], values, atol=ATOL, rtol=RTOL, equal_nan=True)
            forecast = forecast_row(model, features, explainer)
            np.testing.assert_allclose(
                [forecast["raw_prediction"], forecast["prediction"], forecast["clip_adjustment"]],
                [example["raw_prediction"], example["prediction"], example["clip_adjustment"]],
                atol=ATOL, rtol=RTOL,
            )
            detail = forecast["explanation"]
            if detail["status"] != "available":
                raise ValueError("Reloaded champion could not explain the validation probe")
            stored = example["explanation"]
            actual = {item["feature"]: item["value"] for item in detail["contributions"]}
            expected = {item["feature"]: item["value"] for item in stored["contributions"]}
            if actual.keys() != expected.keys():
                raise ValueError("Reloaded champion explanation has different inputs")
            np.testing.assert_allclose(
                [detail["base_value"], *actual.values(), detail["numerical_adjustment"]],
                [stored["base_value"], *(expected[key] for key in actual), stored["numerical_adjustment"]],
                atol=ATOL, rtol=RTOL,
            )
        return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "verify"))
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--artifacts", type=Path, default=Path("artifacts"))
    parser.add_argument("--selection-sha256")
    args = parser.parse_args()
    if args.action == "run" and not args.selection_sha256:
        parser.error("run requires the approved --selection-sha256 from the Phase 2 log")
    started = perf_counter()
    try:
        if args.action == "run":
            manifest = run_final(args.artifacts, args.data, args.selection_sha256)
        else:
            manifest = verify_saved(args.artifacts, args.data)
    except (OSError, ValueError, AssertionError, KeyError) as error:
        print(f"Final evaluation {args.action} failed: {error}", file=sys.stderr)
        return 1
    print(f"Verified bundle {manifest['version']} ({manifest['champion']}) in {perf_counter() - started:.1f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
