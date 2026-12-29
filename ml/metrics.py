"""Count-scale scoring and retrospective segments for the replay experiments."""

import numpy as np
import pandas as pd

PERCENTILES = (25, 50, 75, 90)
DEMAND_BANDS = ("below_p25", "p25_p50", "p50_p75", "p75_p90", "p90_plus")


def clip_predictions(raw: np.ndarray) -> np.ndarray:
    return np.maximum(0.0, raw)


def error_sums(actual: np.ndarray, prediction: np.ndarray) -> tuple[float, float]:
    residual = actual - prediction
    return float(np.abs(residual).sum()), float(np.square(residual).sum())


def demand_thresholds(observed_train: pd.Series) -> list[float]:
    return [float(v) for v in observed_train.quantile(
        [p / 100 for p in PERCENTILES], interpolation="linear"
    )]


def benchmark(actual: np.ndarray, prediction: np.ndarray, weekly_mae: float, cutoff: float) -> dict:
    abs_err, sq_err = error_sums(actual, prediction)
    mae = abs_err / len(actual)
    target_sum = float(actual.sum())
    total_variation = float(np.square(actual - actual.mean()).sum())
    peak = actual >= cutoff
    undefined = {}
    if total_variation == 0:
        undefined["r2"] = "Actual demand has zero variance."
    if target_sum == 0:
        undefined["wape"] = "Total actual demand is zero."
    if weekly_mae == 0:
        undefined["improvement_vs_weekly"] = "Weekly naive MAE is zero."
    if not peak.any():
        undefined["peak_mae"] = "No scored actual met the Train peak cutoff."

    return {
        "mae": mae,
        "rmse": (sq_err / len(actual)) ** 0.5,
        "r2": 1 - sq_err / total_variation if total_variation else None,
        "wape": abs_err / target_sum if target_sum else None,
        "improvement_vs_weekly": (weekly_mae - mae) / weekly_mae if weekly_mae else None,
        "peak_mae": float(np.abs(actual[peak] - prediction[peak]).mean()) if peak.any() else None,
        "undefined_reasons": undefined,
    }


def segment_scores(
    timestamps: pd.DatetimeIndex, actual: np.ndarray, prediction: np.ndarray,
    realized_weather: np.ndarray, cutoffs: list[float],
) -> list[dict]:
    errors = np.abs(actual - prediction)
    hours = timestamps.hour.to_numpy()
    weekends = timestamps.dayofweek.to_numpy() >= 5
    demand = np.searchsorted(cutoffs, actual, side="right")
    groups = {
        "hour": {str(i): hours == i for i in range(24)},
        "day_type": {"weekday": ~weekends, "weekend": weekends},
        "weather": {str(i): realized_weather == i for i in range(1, 5)},
        "demand_band": {name: demand == i for i, name in enumerate(DEMAND_BANDS)},
    }
    return [
        {
            "group": group, "bin": label, "count": int(mask.sum()),
            "mae": float(errors[mask].mean()) if mask.any() else None,
        }
        for group, bins in groups.items()
        for label, mask in bins.items()
    ]
