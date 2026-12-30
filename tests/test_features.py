from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import pytest

from ml.calendar import calendar_features, validate_source_calendar
from ml.data import START, hourly_index, reindex_hourly
from ml.features import (
    FEATURE_NAMES,
    LAGS,
    REQUIRED_LAGS,
    ROLLING_STATS,
    WEATHER_COLUMNS,
    WINDOW_MINIMUMS,
    build_features,
    features_for_hour,
)
from ml.splits import eligibility, score_index


@pytest.fixture
def observations():
    hours = pd.date_range(START, periods=245, freq="h", name="timestamp")
    data = {"cnt": np.arange(len(hours), dtype=float)}
    data.update({name: np.linspace(0, 1, len(hours)) for name in WEATHER_COLUMNS})
    data.update({"casual": 1000, "registered": 2000, "instant": 3000, "yr": 0})
    return pd.DataFrame(data, index=hours)


@pytest.mark.parametrize("offset", [0, 24, 168, 169, 202, 239])
def test_causality_and_batch_single_parity(observations, offset):
    hours = observations.index
    target = hours[offset]
    observations = observations.drop(index=hours[167])
    reference = build_features(observations, hours).loc[[target]]
    changed = observations.copy()
    changed.loc[target:, ["cnt", *WEATHER_COLUMNS]] += 1_000_000
    actual = build_features(changed, hours).loc[[target]]
    past_only = features_for_hour(observations.loc[observations.index < target], target)
    pd.testing.assert_frame_equal(actual, reference, check_freq=False)
    pd.testing.assert_frame_equal(past_only, reference, check_freq=False, atol=1e-9, rtol=1e-9)
    assert tuple(reference.columns) == FEATURE_NAMES
    assert not ({"cnt", "casual", "registered", "instant", "yr", "source_row"} | set(WEATHER_COLUMNS)) & set(FEATURE_NAMES)


def test_lags_and_weather_use_exact_hours(observations):
    hours = observations.index
    target = hours[210]
    gap = target - timedelta(hours=1)
    without_previous = observations.drop(index=gap)
    features = build_features(without_previous, hours).loc[target]
    assert pd.isna(features["lag_1"])
    assert all(pd.isna(features[f"{name}_lag_1"]) for name in WEATHER_COLUMNS)
    for lag in LAGS[1:]:
        expected = observations.loc[target - timedelta(hours=lag), "cnt"]
        assert features[f"lag_{lag}"] == expected

    with_previous = features_for_hour(observations, target).iloc[0]
    for name in WEATHER_COLUMNS:
        assert with_previous[f"{name}_lag_1"] == observations.loc[gap, name]
    observations.loc[gap, "cnt"] = 723
    assert features_for_hour(observations, target).iloc[0]["lag_1"] == 723
    assert with_previous["lag_1"] != 723


@pytest.mark.parametrize(("window", "minimum"), WINDOW_MINIMUMS.items())
def test_rolling_observation_threshold_and_sample_std(observations, window, minimum):
    target = observations.index[199]
    window_index = observations.index[199-window:199]
    kept = window_index[:minimum]
    dropped = window_index[minimum:]
    at_threshold = observations.drop(index=dropped)
    below_threshold = at_threshold.drop(index=kept[-1])
    expected = observations.loc[kept, "cnt"]
    result = features_for_hour(at_threshold, target).iloc[0]
    missing = features_for_hour(below_threshold, target).iloc[0]
    for stat in ROLLING_STATS:
        column = f"rolling_{stat}_{window}"
        assert result[column] == pytest.approx(getattr(expected, stat)())
        assert pd.isna(missing[column])


@pytest.mark.parametrize(("lag", "result"), [
    (0, "missing_target"),
    *((lag, "missing_required_lag") for lag in REQUIRED_LAGS),
    (3, "eligible"),
])
def test_eligibility_uses_presence_of_target_and_only_required_lags(observations, lag, result):
    target = observations.index[200]
    gap = target - timedelta(hours=lag)
    grid = reindex_hourly(observations.drop(index=gap), observations.index)
    assert eligibility(grid).loc[target] == result


def test_missing_target_has_priority_and_coverage_reconciles(observations):
    hours = observations.index
    dropped = [hours[200], hours[199]]
    grid = reindex_hourly(observations.drop(index=dropped), hours)
    status = eligibility(grid)
    assert status.loc[hours[200]] == "missing_target"
    scoring = score_index(status, hours[197], hours[203])
    assert scoring.timestamps.tolist() == [hours[197], hours[198], hours[202]]
    assert scoring.coverage == {
        "grid_hours": 6, "observed_hours": 4, "eligible_hours": 3,
        "excluded_target": 2, "excluded_lag": 1, "coverage": 0.5,
    }


def test_calendar_independent_of_missing_observations():
    hours = pd.DatetimeIndex(["2012-03-21 08:00", "2012-12-25 02:00"])
    result = calendar_features(hours)
    assert result.loc[hours[0], ["season", "weekday", "working_day", "holiday"]].tolist() == [2, 2, 1, 0]
    assert result.loc[hours[1], ["season", "weekday", "working_day", "holiday"]].tolist() == [1, 1, 0, 1]
    assert result.loc[hours[0], "hour_sin"] == pytest.approx(np.sin(2 * np.pi * 8 / 24))

    observed = pd.DataFrame(
        {"hr": [8, 2], "weekday": [3, 2], "mnth": [3, 12], "season": [2, 1],
         "holiday": [0, 1], "workingday": [1, 0]},
        index=hours,
    )
    validate_source_calendar(observed)
    observed.loc[hours[1], "holiday"] = 0
    with pytest.raises(ValueError, match="source holiday"):
        validate_source_calendar(observed)


def test_grid_must_keep_elapsed_missing_hours(observations):
    with pytest.raises(ValueError, match="contiguous"):
        build_features(observations, observations.index.delete(10))
    empty = observations.iloc[:0]
    hour = pd.Timestamp(datetime(2011, 1, 1))
    first = build_features(empty, hourly_index(end=hour + timedelta(hours=1)))
    assert first["lag_1"].isna().all()
