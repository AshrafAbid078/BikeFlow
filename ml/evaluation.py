"""Refit frozen candidates and evaluate an ordered, common holdout index."""

from datetime import timedelta
from pathlib import Path

import pandas as pd

from ml.calendar import validate_source_calendar
from ml.data import END, hourly_index, parse_hour_csv, reindex_hourly, verify_hour_csv
from ml.features import build_features
from ml.metrics import benchmark, clip_predictions, error_sums, segment_scores
from ml.models import MODEL_ORDER, fit_model, predict_raw
from ml.selection import read_selection_data
from ml.splits import PARTITIONS, VALIDATION_END, eligibility, fit_index, score_index


def refit_frozen(data_path: Path, frozen: dict):
    """Refit on observed Train plus Validation only, with frozen hyperparameters."""
    data = read_selection_data(data_path)
    fit = fit_index(data.grid, VALIDATION_END)
    features = data.features.loc[fit]
    target = data.grid.loc[fit, "cnt"]
    models = {
        name: fit_model(name, frozen["tuned"].get(name, {}).get("settings", {}), features, target)
        for name in MODEL_ORDER
    }
    return data, features, models


def load_holdout(data_path: Path) -> tuple:
    """Open the original file for final evaluation after refit has completed."""
    payload = data_path.read_bytes()
    verify_hour_csv(payload)
    observed = parse_hour_csv(payload)
    validate_source_calendar(observed)
    hours = hourly_index()
    grid = reindex_hourly(observed, hours)
    common = score_index(eligibility(grid), VALIDATION_END, END)
    features = build_features(observed, hours).loc[common.timestamps]
    return grid, common, features


def evaluate_holdout(grid, common, features, models: dict, cutoffs: list[float]) -> tuple:
    """Generate one prediction per candidate and eligible hour using frozen models."""
    if not features.index.equals(common.timestamps):
        raise ValueError("Holdout features differ from the common scoring hours")
    actual = grid.loc[common.timestamps, "cnt"].to_numpy(dtype=float)
    weather = grid.loc[common.timestamps, "weathersit"].to_numpy(dtype=int)
    raw = {name: predict_raw(models[name], features) for name in MODEL_ORDER}
    weekly_abs, _ = error_sums(actual, clip_predictions(raw["weekly_naive"]))
    weekly_mae = weekly_abs / len(actual)

    rows, segments, predictions = [], {}, []
    for model in MODEL_ORDER:
        clipped = clip_predictions(raw[model])
        rows.append({
            "split": "test", "model": model, **benchmark(actual, clipped, weekly_mae, cutoffs[-1]),
        })
        segments[model] = segment_scores(common.timestamps, actual, clipped, weather, cutoffs)
        predictions.append(pd.DataFrame({
            "split": "test", "model": model, "target_timestamp": common.timestamps,
            "actual": actual.astype(int), "raw_prediction": raw[model],
            "prediction": clipped, "residual": actual - clipped,
        }))
    return rows, segments, pd.concat(predictions, ignore_index=True)


def inclusive_ranges() -> dict:
    return {
        name: {"start": start.date().isoformat(), "end": (end - timedelta(hours=1)).date().isoformat()}
        for name, (start, end) in PARTITIONS.items()
    }
