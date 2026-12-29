"""Run the predeclared Phase 2 search and freeze the validation decision."""

import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter

from threadpoolctl import threadpool_limits

from ml.features import feature_specification
from ml.metrics import PERCENTILES
from ml.models import (
    MODEL_ORDER, SEED, TRIALS_PER_MODEL, preprocessing_specification, trial_configurations,
)
from ml.selection import (
    build_scoring_indexes, environment_versions, read_selection_data, tune_configurations,
    validate_candidates,
)
from ml.splits import split_specification
from scripts.prepare_data import DEFAULT_DATA, write_atomic

REPORTS = Path("artifacts/reports")
ROOT = Path(__file__).resolve().parents[1]
SOURCE_PATHS = (
    "ml/calendar.py", "ml/data.py", "ml/features.py", "ml/metrics.py", "ml/models.py",
    "ml/selection.py", "ml/splits.py", "pyproject.toml", "scripts/select_models.py", "uv.lock",
)


def source_identity() -> dict:
    try:
        revision = subprocess.run(
            ["git", "rev-parse", "--verify", "HEAD"], cwd=ROOT,
            check=False, capture_output=True, text=True,
        )
        commit = revision.stdout.strip() if revision.returncode == 0 else None
    except FileNotFoundError:
        commit = None
    return {
        "git_commit": commit,
        "files": [
            {"path": name, "sha256": sha256((ROOT / name).read_bytes()).hexdigest()}
            for name in SOURCE_PATHS
        ],
    }


def save_json(path: Path, document: dict) -> None:
    contents = json.dumps(document, indent=2, allow_nan=False) + "\n"
    write_atomic(path, contents.encode("utf-8"))


def save_indexes(path: Path, folds: list, validation) -> None:
    from io import StringIO

    buffer = StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(("split", "target_timestamp"))
    indexes = [(f"fold_{fold.number}", fold.score) for fold in folds]
    for name, index in [*indexes, ("validation", validation)]:
        writer.writerows((name, hour.isoformat()) for hour in index.timestamps)
    write_atomic(path, buffer.getvalue().encode("utf-8"))


def select(data_path: Path, reports: Path) -> str:
    frozen_path = reports / "selection.json"
    if frozen_path.exists():
        raise ValueError(f"{frozen_path} is already frozen. Use a separate --reports-dir to reproduce it.")

    source = source_identity()
    environment = environment_versions()
    data = read_selection_data(data_path)
    folds, validation = build_scoring_indexes(data.grid)
    settings = trial_configurations()
    trial_report = {
        "status": "planned", "seed": SEED, "trials_per_model": TRIALS_PER_MODEL,
        "environment": environment, "configurations": settings,
        "folds": [{"fold": fold.number, "fit_rows": len(fold.fit), **fold.score.coverage} for fold in folds],
    }
    save_json(reports / "trials.json", trial_report)
    save_indexes(reports / "scoring_index.csv", folds, validation)
    print(f"Common validation index: {len(validation.timestamps)} eligible hours", flush=True)
    with threadpool_limits(limits=1):
        trials, selected = tune_configurations(data, folds, settings, lambda msg: print(msg, flush=True))
        metrics, predictions, effective = validate_candidates(data, validation, selected)
    save_json(reports / "trials.json", {**trial_report, "status": "complete", "trials": trials})
    save_json(reports / "validation_metrics.json", metrics)
    csv_text = predictions.to_csv(index=False, date_format="%Y-%m-%dT%H:%M:%S", lineterminator="\n")
    write_atomic(reports / "validation_predictions.csv", csv_text.encode("utf-8"))

    artifact_names = ("scoring_index.csv", "trials.json", "validation_metrics.json", "validation_predictions.csv")
    frozen = {
        "schema_version": 1,
        "data_sha256": data.data_sha256,
        "source": source,
        "environment": environment,
        "seed": SEED,
        "estimator_threads": 1,
        "features": feature_specification(),
        "splits": split_specification(),
        "model_order": list(MODEL_ORDER),
        "preprocessing": preprocessing_specification(),
        "tuned": {
            model: {"trial": run["trial"], "settings": run["settings"],
                    "pooled_mae": run["pooled_mae"], "pooled_rmse": run["pooled_rmse"]}
            for model, run in selected.items()
        },
        "fitted_parameters": effective,
        "scoring": {
            "champion_rank": ["mae", "rmse", "model_order"],
            "trial_rank": ["pooled_mae", "pooled_rmse", "trial"],
            "clipping_floor": 0,
            "train_percentiles": list(PERCENTILES),
            "peak_cutoff": metrics["peak_cutoff"],
            "demand_cutoffs": metrics["demand_cutoffs"],
        },
        "validation": {"coverage": metrics["coverage"], "benchmarks": metrics["benchmarks"]},
        "champion": metrics["champion"],
        "files": {name: sha256((reports / name).read_bytes()).hexdigest() for name in artifact_names},
    }
    save_json(frozen_path, frozen)
    return sha256(frozen_path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--reports-dir", type=Path, default=REPORTS)
    args = parser.parse_args()
    started = perf_counter()
    try:
        digest = select(args.data, args.reports_dir)
    except (OSError, ValueError) as error:
        print(f"Model selection failed: {error}", file=sys.stderr)
        return 1
    print(f"Frozen selection SHA-256: {digest}")
    print(f"Elapsed: {perf_counter() - started:.1f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
