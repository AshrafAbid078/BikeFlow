"""Shared one-hour-ahead feature builder for batch and single-hour replay."""

from datetime import timedelta

import pandas as pd

from ml.calendar import CALENDAR_COLUMNS, calendar_features
from ml.data import END, NORMALIZED, ONE_HOUR, START, hourly_index

LAGS = (1, 2, 3, 24, 48, 168)
REQUIRED_LAGS = (1, 24, 168)
WINDOW_MINIMUMS = {3: 3, 24: 18, 168: 126}
ROLLING_STATS = ("mean", "std", "min", "max")
WEATHER_COLUMNS = (*NORMALIZED, "weathersit")
OBSERVATION_COLUMNS = ("cnt", *WEATHER_COLUMNS)
NULLABLE_FEATURES = (
    *(f"lag_{lag}" for lag in LAGS),
    *(f"rolling_{stat}_{window}" for window in WINDOW_MINIMUMS for stat in ROLLING_STATS),
    *(f"{column}_lag_1" for column in WEATHER_COLUMNS),
)
FEATURE_NAMES = (*CALENDAR_COLUMNS, *NULLABLE_FEATURES)
FEATURE_DTYPE = "float64"
HISTORY_HOURS = max(LAGS)


def _require_hour_grid(hours: pd.DatetimeIndex) -> None:
    if (
        hours.empty or hours.tz is not None or not hours.equals(hours.floor("h"))
        or not hourly_index(hours[0], hours[-1] + ONE_HOUR).equals(hours)
    ):
        raise ValueError("Features require a nonempty, contiguous dataset-local hourly grid")


def build_features(observations: pd.DataFrame, hours: pd.DatetimeIndex) -> pd.DataFrame:
    """Build features over a grid that includes all available warm-up hours."""
    _require_hour_grid(hours)
    if observations.index.tz is not None or not observations.index.is_unique:
        raise ValueError("Observations require unique dataset-local timestamps")
    if not observations.index.equals(observations.index.floor("h")):
        raise ValueError("Observations must align to exact hours")
    calendar = calendar_features(hours)
    weather_and_count = observations.loc[:, list(OBSERVATION_COLUMNS)].reindex(hours)
    weather_and_count = weather_and_count.astype(FEATURE_DTYPE)
    counts = weather_and_count["cnt"]
    features = {f"lag_{lag}": counts.shift(lag) for lag in LAGS}
    past_counts = counts.shift(1)
    for window, minimum in WINDOW_MINIMUMS.items():
        rolling = past_counts.rolling(window, min_periods=minimum)
        features[f"rolling_mean_{window}"] = rolling.mean()
        features[f"rolling_std_{window}"] = rolling.std(ddof=1)
        features[f"rolling_min_{window}"] = rolling.min()
        features[f"rolling_max_{window}"] = rolling.max()
    for column in WEATHER_COLUMNS:
        features[f"{column}_lag_1"] = weather_and_count[column].shift(1)
    return pd.concat([calendar, pd.DataFrame(features, index=hours)], axis=1)


def features_for_hour(history: pd.DataFrame, target: pd.Timestamp) -> pd.DataFrame:
    """Use the same builder with a past-only view and a known target calendar."""
    target = pd.Timestamp(target)
    if target.tz is not None or pd.isna(target) or not START <= target < END or target != target.floor("h"):
        raise ValueError("Target must be an exact dataset-local hour in 2011-2012")
    start = max(pd.Timestamp(START), target - timedelta(hours=HISTORY_HOURS))
    past = history.loc[(history.index >= start) & (history.index < target)]
    hours = hourly_index(start, target + ONE_HOUR)
    return build_features(past, hours).iloc[[-1]]


def feature_specification() -> dict:
    return {
        "columns": [{"name": name, "dtype": FEATURE_DTYPE} for name in FEATURE_NAMES],
        "demand_lags_hours": list(LAGS),
        "rolling_minimum_observed": {str(k): v for k, v in WINDOW_MINIMUMS.items()},
        "rolling_std_ddof": 1,
        "weather_lag_hours": 1,
        "calendar_weekday": "Monday=0",
    }
