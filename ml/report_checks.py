"""Audit saved comparison records without refitting or predicting the holdout."""

import numpy as np
import pandas as pd

from ml.artifacts import json_data
from ml.data import hourly_index, parse_hour_csv, reindex_hourly
from ml.metrics import benchmark, clip_predictions, error_sums, segment_scores
from ml.models import BASELINE_LAGS, MODEL_ORDER
from ml.splits import PARTITIONS, eligibility, score_index

PREDICTION_COLUMNS = (
    "split", "model", "target_timestamp", "actual", "raw_prediction", "prediction", "residual",
)


def assert_prediction_pairs(frame: pd.DataFrame, common: dict) -> None:
    if tuple(frame.columns) != PREDICTION_COLUMNS:
        raise ValueError("Prediction CSV schema differs from the report contract")
    if set(frame["split"]) != set(common) or set(frame["model"]) != set(MODEL_ORDER):
        raise ValueError("Prediction CSV contains an unexpected split or model")
    if frame.duplicated(["split", "model", "target_timestamp"]).any():
        raise ValueError("Duplicate split, model and timestamp in predictions")
    for split, index in common.items():
        for name in MODEL_ORDER:
            actual = pd.DatetimeIndex(frame.loc[
                (frame["split"] == split) & (frame["model"] == name), "target_timestamp"
            ])
            if not actual.equals(index):
                raise ValueError(f"Incomplete or unordered scoring hours for {split}/{name}")


def audit_saved_reports(reports, data_path) -> dict:
    metrics = json_data(reports / "metrics.json")
    expected_validation = json_data(reports / "validation_metrics.json")
    predictions = pd.read_csv(
        reports / "predictions.csv", parse_dates=["target_timestamp"], float_precision="round_trip",
    )
    grid = reindex_hourly(parse_hour_csv(data_path.read_bytes()), hourly_index())
    status = eligibility(grid)
    indexes = {split: score_index(status, *PARTITIONS[split]) for split in ("validation", "test")}
    assert_prediction_pairs(predictions, {key: index.timestamps for key, index in indexes.items()})

    combined = (reports / "predictions.csv").read_bytes().splitlines(keepends=True)
    reference = (reports / "validation_predictions.csv").read_bytes().splitlines(keepends=True)
    if combined[:len(reference)] != reference or (
        metrics["benchmarks"][:len(MODEL_ORDER)] != expected_validation["benchmarks"]
        or metrics["segments"]["validation"] != expected_validation["segments"]
        or metrics["coverage"][0] != expected_validation["coverage"]
    ):
        raise ValueError("Combined report must preserve the approved validation results")
    december = (reports / "test_predictions.csv").read_bytes().splitlines(keepends=True)
    if december != [combined[0], *combined[len(reference):]]:
        raise ValueError("Combined report differs from the saved December predictions")

    actual_benchmarks = []
    computed_coverage = []
    for split, index in indexes.items():
        computed_coverage.append({"split": split, **index.coverage})
        rows = predictions.loc[predictions["split"] == split]
        target = grid.loc[index.timestamps, "cnt"].to_numpy(dtype=float)
        weather = grid.loc[index.timestamps, "weathersit"].to_numpy(dtype=int)
        weekly = rows.loc[rows["model"] == "weekly_naive", "prediction"].to_numpy(dtype=float)
        weekly_sum, _ = error_sums(target, weekly)
        for name in MODEL_ORDER:
            model = rows.loc[rows["model"] == name]
            raw = model["raw_prediction"].to_numpy(dtype=float)
            clipped = model["prediction"].to_numpy(dtype=float)
            if not np.isfinite(raw).all() or not np.array_equal(clip_predictions(raw), clipped):
                raise ValueError(f"Saved clipping differs for {split}/{name}")
            if not (np.array_equal(model["actual"], target)
                    and np.array_equal(model["residual"], target - clipped)):
                raise ValueError(f"Actual or residual differs for {split}/{name}")
            if name in BASELINE_LAGS:
                lag = int(BASELINE_LAGS[name].split("_")[-1])
                past = grid["cnt"].shift(lag).loc[index.timestamps].to_numpy(dtype=float)
                if not np.array_equal(raw, past):
                    raise ValueError(f"Saved baseline lag differs for {split}/{name}")
            actual_benchmarks.append({
                "split": split, "model": name,
                **benchmark(target, clipped, weekly_sum / len(target), metrics["peak_cutoff"]),
            })
            expected = segment_scores(index.timestamps, target, clipped, weather, metrics["demand_cutoffs"])
            if expected != metrics["segments"][split][name]:
                raise ValueError(f"Saved error segments differ for {split}/{name}")
    if actual_benchmarks != metrics["benchmarks"] or computed_coverage != metrics["coverage"]:
        raise ValueError("Saved benchmark metrics or coverage differ from prediction records")
    test_index = pd.read_csv(reports / "test_scoring_index.csv", parse_dates=["target_timestamp"])
    if not pd.DatetimeIndex(test_index["target_timestamp"]).equals(indexes["test"].timestamps):
        raise ValueError("Saved December scoring index differs from data eligibility")
    return {"rows": len(predictions), "test_coverage": indexes["test"].coverage}
