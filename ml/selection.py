"""Chronological tuning and validation. This module never parses December outcomes."""

from collections.abc import Callable
from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
import platform

import pandas as pd

from ml.calendar import validate_source_calendar
from ml.data import TRAIN_END, hourly_index, parse_hour_csv, reindex_hourly, verify_hour_csv
from ml.features import build_features
from ml.metrics import benchmark, clip_predictions, demand_thresholds, error_sums, segment_scores
from ml.models import (
    LEARNED_MODELS, MODEL_ORDER, fit_model, fitted_parameters, predict_raw,
)
from ml.splits import (
    FOLDS, VALIDATION_END, ScoreIndex, eligibility, fit_index, score_index, target_presence,
)


@dataclass
class SelectionData:
    data_sha256: str
    grid: pd.DataFrame
    features: pd.DataFrame


@dataclass
class Fold:
    number: int
    fit: pd.DatetimeIndex
    score: ScoreIndex


def read_selection_data(path: Path) -> SelectionData:
    payload = path.read_bytes()
    digest = verify_hour_csv(payload)
    observed = parse_hour_csv(payload, before=VALIDATION_END.date())
    validate_source_calendar(observed)
    hours = hourly_index(end=VALIDATION_END)
    grid = reindex_hourly(observed, hours)
    return SelectionData(digest, grid, build_features(observed, hours))


def build_scoring_indexes(grid: pd.DataFrame) -> tuple[list[Fold], ScoreIndex]:
    status = eligibility(grid)
    folds = [
        Fold(i, fit_index(grid, start), score_index(status, start, end))
        for i, (start, end) in enumerate(FOLDS, start=1)
    ]
    return folds, score_index(status, TRAIN_END, VALIDATION_END)


def tune_configurations(
    data: SelectionData, folds: list[Fold], configurations: dict, progress: Callable[[str], None],
) -> tuple[dict, dict]:
    fold_frames = [
        (
            fold, data.features.loc[fold.fit], data.grid.loc[fold.fit, "cnt"],
            data.features.loc[fold.score.timestamps],
            data.grid.loc[fold.score.timestamps, "cnt"].to_numpy(dtype=float),
        )
        for fold in folds
    ]
    completed = {}
    selected = {}
    for model in LEARNED_MODELS:
        runs = []
        for number, params in enumerate(configurations[model], start=1):
            scores = []
            for fold, x_fit, y_fit, x_score, y_score in fold_frames:
                fitted = fit_model(model, params, x_fit, y_fit)
                prediction = clip_predictions(predict_raw(fitted, x_score))
                abs_sum, sq_sum = error_sums(y_score, prediction)
                n = len(y_score)
                scores.append({
                    "fold": fold.number, "fit_rows": len(y_fit), "score_rows": n,
                    "sum_abs_error": abs_sum, "sum_squared_error": sq_sum,
                    "mae": abs_sum / n, "rmse": (sq_sum / n) ** 0.5,
                })
            total = sum(score["score_rows"] for score in scores)
            runs.append({
                "trial": number, "settings": params, "folds": scores,
                "pooled_mae": sum(score["sum_abs_error"] for score in scores) / total,
                "pooled_rmse": (sum(score["sum_squared_error"] for score in scores) / total) ** 0.5,
            })
            if number == 1 or number % 5 == 0:
                progress(f"{model}: {number}/{len(configurations[model])} trials complete")
        completed[model] = runs
        selected[model] = choose_trial(runs)
    return completed, selected


def choose_trial(runs: list[dict]) -> dict:
    return min(runs, key=lambda run: (run["pooled_mae"], run["pooled_rmse"], run["trial"]))


def choose_champion(rows: list[dict]) -> str:
    return min(rows, key=lambda row: (row["mae"], row["rmse"], MODEL_ORDER.index(row["model"])))["model"]


def validate_candidates(data: SelectionData, validation: ScoreIndex, selected: dict) -> tuple:
    hours = validation.timestamps
    fit = fit_index(data.grid, TRAIN_END)
    present_train = target_presence(data.grid) & (data.grid.index < TRAIN_END)
    cutoffs = demand_thresholds(data.grid.loc[present_train, "cnt"])
    x_fit, y_fit = data.features.loc[fit], data.grid.loc[fit, "cnt"]
    x_score = data.features.loc[hours]
    actual = data.grid.loc[hours, "cnt"].to_numpy(dtype=float)
    realized_weather = data.grid.loc[hours, "weathersit"].to_numpy(dtype=int)

    predictions = {}
    effective = {}
    for model in MODEL_ORDER:
        params = selected[model]["settings"] if model in selected else {}
        fitted = fit_model(model, params, x_fit, y_fit)
        raw = predict_raw(fitted, x_score)
        predictions[model] = raw, clip_predictions(raw)
        effective[model] = fitted_parameters(model, fitted)

    weekly_abs, _ = error_sums(actual, predictions["weekly_naive"][1])
    weekly_mae = weekly_abs / len(actual)
    benchmarks, segments, frames = [], {}, []
    for model, (raw, prediction) in predictions.items():
        benchmarks.append({
            "split": "validation", "model": model,
            **benchmark(actual, prediction, weekly_mae, cutoffs[-1]),
        })
        segments[model] = segment_scores(hours, actual, prediction, realized_weather, cutoffs)
        frames.append(pd.DataFrame({
            "split": "validation", "model": model, "target_timestamp": hours,
            "actual": actual.astype(int), "raw_prediction": raw, "prediction": prediction,
            "residual": actual - prediction,
        }))
    metrics = {
        "champion": choose_champion(benchmarks), "fit_rows": len(fit),
        "peak_cutoff": cutoffs[-1], "demand_cutoffs": cutoffs,
        "coverage": {"split": "validation", **validation.coverage},
        "benchmarks": benchmarks, "segments": segments,
    }
    return metrics, pd.concat(frames, ignore_index=True), effective


def environment_versions() -> dict[str, str]:
    packages = ["numpy", "pandas", "scikit-learn", "scipy", "joblib", "threadpoolctl"]
    try:
        version("xgboost-cpu")
        packages.append("xgboost-cpu")
    except PackageNotFoundError:
        packages.append("xgboost")
    return {"python": platform.python_version(), **{name: version(name) for name in packages}}
