"""Read saved evaluation reports and check their agreement with the source clock."""

from pathlib import Path

import numpy as np
import pandas as pd

from backend.app import schemas as s
from ml.artifacts import json_data
from ml.data import hourly_index, reindex_hourly
from ml.evaluation import inclusive_ranges
from ml.explain import explanation_method
from ml.metrics import (
    benchmark,
    clip_predictions,
    demand_thresholds,
    error_sums,
    segment_scores,
)
from ml.models import BASELINE_LAGS, MODEL_ORDER
from ml.report_checks import assert_prediction_pairs
from ml.splits import PARTITIONS, eligibility, score_index


class Reports:
    def __init__(
        self, metrics: dict, models: s.Models, evaluations: dict, data_audit: dict
    ):
        self.metrics = metrics
        self.models = models
        self.evaluations = evaluations
        self.data_audit = data_audit

    @classmethod
    def load(cls, root: Path, manifest: dict, observed: pd.DataFrame) -> "Reports":
        reports = root / "reports"
        metrics = json_data(reports / "metrics.json")
        frozen = json_data(reports / "selection.json")
        if (
            metrics["coverage"][0] != frozen["validation"]["coverage"]
            or metrics["benchmarks"][: len(MODEL_ORDER)]
            != frozen["validation"]["benchmarks"]
        ):
            raise ValueError(
                "Comparison does not preserve the frozen validation results"
            )
        ranges = inclusive_ranges()
        cutoffs = demand_thresholds(
            observed.loc[observed.index < PARTITIONS["train"][1], "cnt"]
        )
        if (
            any(metrics[part] != bounds for part, bounds in ranges.items())
            or metrics["demand_cutoffs"] != cutoffs
            or metrics["peak_cutoff"] != cutoffs[-1]
        ):
            raise ValueError("Comparison ranges or Train cutoffs are inconsistent")
        models = s.Models(
            active_version=manifest["version"],
            versions=[],
            champion=manifest["champion"],
            train=ranges["train"],
            validation=ranges["validation"],
            test=ranges["test"],
            peak_cutoff=metrics["peak_cutoff"],
            coverage=metrics["coverage"],
            benchmarks=metrics["benchmarks"],
        )
        importance = json_data(reports / "global_importance.json")
        if (
            importance["reference"] != ranges["validation"]
            or importance["method"] != explanation_method(models.champion)
            or importance["reference_eligible_hours"]
            != models.coverage[0].eligible_hours
        ):
            raise ValueError("Global explanation reference is inconsistent")
        global_report = s.Global.model_validate(
            {key: importance[key] for key in s.Global.model_fields}
        )

        audit = json_data(reports / "data_audit.json")
        grid = reindex_hourly(observed, hourly_index())
        if (
            audit["source"]["sha256"] != manifest["data_sha256"]
            or audit["observed_rows"] != len(observed)
            or audit["grid_hours"] != len(grid)
            or audit["missing_hours"] != len(grid) - len(observed)
        ):
            raise ValueError("Dataset audit is inconsistent")
        predictions = pd.read_csv(
            reports / "predictions.csv",
            parse_dates=["target_timestamp"],
            float_precision="round_trip",
        )
        combined = (reports / "predictions.csv").read_bytes().splitlines(keepends=True)
        validation = (
            (reports / "validation_predictions.csv")
            .read_bytes()
            .splitlines(keepends=True)
        )
        holdout = (
            (reports / "test_predictions.csv").read_bytes().splitlines(keepends=True)
        )
        if (
            combined[: len(validation)] != validation
            or [combined[0], *combined[len(validation) :]] != holdout
        ):
            raise ValueError("Combined predictions differ from the split reports")
        status = eligibility(grid)
        indexes = {
            split: score_index(status, *PARTITIONS[split])
            for split in ("validation", "test")
        }
        assert_prediction_pairs(
            predictions, {split: index.timestamps for split, index in indexes.items()}
        )
        if metrics["coverage"] != [
            {"split": split, **index.coverage} for split, index in indexes.items()
        ]:
            raise ValueError("Comparison coverage differs from the source clock")
        test_hours = pd.read_csv(
            reports / "test_scoring_index.csv", parse_dates=["target_timestamp"]
        )
        if not pd.DatetimeIndex(test_hours["target_timestamp"]).equals(
            indexes["test"].timestamps
        ):
            raise ValueError("Saved test scoring index differs from eligibility")

        evaluations = {}
        verified_benchmarks = []
        for split, index in indexes.items():
            split_rows = predictions.loc[predictions["split"].eq(split)]
            actual = grid.loc[index.timestamps, "cnt"].to_numpy(dtype=float)
            weather = grid.loc[index.timestamps, "weathersit"].to_numpy(dtype=int)
            weekly = split_rows.loc[
                split_rows["model"].eq("weekly_naive"), "prediction"
            ].to_numpy(dtype=float)
            weekly_mae = error_sums(actual, weekly)[0] / len(actual)
            for model in MODEL_ORDER:
                rows = split_rows.loc[split_rows["model"].eq(model)]
                raw = rows["raw_prediction"].to_numpy(dtype=float)
                predicted = rows["prediction"].to_numpy(dtype=float)
                if (
                    not np.isfinite(raw).all()
                    or not np.array_equal(clip_predictions(raw), predicted)
                    or not np.array_equal(rows["actual"], actual)
                    or not np.array_equal(rows["residual"], actual - predicted)
                ):
                    raise ValueError("Saved prediction values are inconsistent")
                if model in BASELINE_LAGS:
                    lag = int(BASELINE_LAGS[model].split("_")[-1])
                    if not np.array_equal(
                        grid["cnt"]
                        .shift(lag)
                        .loc[index.timestamps]
                        .to_numpy(dtype=float),
                        raw,
                    ):
                        raise ValueError(
                            "Saved baseline values disagree with earlier observations"
                        )
                verified_benchmarks.append(
                    {
                        "split": split,
                        "model": model,
                        **benchmark(actual, predicted, weekly_mae, cutoffs[-1]),
                    }
                )
                segments = metrics["segments"][split][model]
                if segments != segment_scores(
                    index.timestamps, actual, predicted, weather, cutoffs
                ):
                    raise ValueError("Saved diagnostics differ from prediction records")
                evaluations[split, model] = s.Evaluation.model_validate(
                    {
                        "version": models.active_version,
                        "split": split,
                        "model": model,
                        "points": rows.loc[:, list(s.Point.model_fields)].to_dict(
                            "records"
                        ),
                        "segments": sorted(
                            segments, key=lambda segment: segment["group"]
                        ),
                        "global_importance": global_report
                        if model == models.champion
                        else None,
                    }
                )
        if verified_benchmarks != metrics["benchmarks"]:
            raise ValueError("Saved metrics differ from prediction records")
        return cls(metrics, models, evaluations, audit)

    def evaluation(self, query: s.EvaluationQuery) -> s.Evaluation:
        return self.evaluations[query.split, query.model or self.models.champion]
