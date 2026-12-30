import random
from datetime import datetime, timedelta
from hashlib import sha256

import numpy as np
import pandas as pd
import pytest
from threadpoolctl import threadpool_limits

from ml import data
from ml.features import (
    FEATURE_NAMES,
    WEATHER_COLUMNS,
    build_features,
    features_for_hour,
)
from ml.metrics import benchmark, clip_predictions, demand_thresholds, segment_scores
from ml.models import (
    BASELINE_LAGS,
    LEARNED_MODELS,
    MODEL_ORDER,
    SEED,
    fit_model,
    make_model,
    predict_raw,
    trial_configurations,
)
from ml.selection import (
    build_scoring_indexes,
    choose_champion,
    choose_trial,
    read_selection_data,
)
from ml.splits import FOLDS, VALIDATION_END, fit_index


def test_fold_boundaries_are_expanding_and_preserve_the_past():
    end = VALIDATION_END
    hours = data.hourly_index(end=end)
    grid = pd.DataFrame({"cnt": 3, "source_row": True}, index=hours)
    folds, validation = build_scoring_indexes(grid)
    for fold, (start, stop) in zip(folds, FOLDS, strict=True):
        assert fold.fit[0] == data.START + timedelta(hours=168)
        assert fold.fit[-1] == start - timedelta(hours=1)
        assert fold.score.timestamps[0] == start
        assert fold.score.timestamps[-1] == stop - timedelta(hours=1)
        assert fold.score.coverage["coverage"] == 1
        assert fold.fit.intersection(fold.score.timestamps).empty
    assert validation.timestamps[0] == data.TRAIN_END
    assert validation.timestamps[-1] == end - timedelta(hours=1)
    assert validation.coverage["eligible_hours"] == validation.coverage["grid_hours"] == 1464
    grid.loc[data.START + timedelta(hours=168), "source_row"] = False
    assert fit_index(grid, FOLDS[0][0])[0] == data.START + timedelta(hours=169)


def test_exact_trial_counts_seed_and_first_sample():
    runs = trial_configurations()
    assert tuple(runs) == LEARNED_MODELS
    assert SEED == 42
    assert list(runs["ridge"][0].values()) == [0.0001]
    assert list(runs["ridge"][-1].values()) == [10000.0]
    assert all(len(trials) == len({tuple(row.items()) for row in trials}) == 20 for trials in runs.values())
    from itertools import product

    rf_space = list(product([100, 200], [8, 16, None], [1, 3, 8], [0.6, 1.0]))
    xgb_space = list(product([100, 250], [3, 5, 7], [0.03, 0.1], [0.8, 1.0], [0.8, 1.0]))
    for model, space in [("random_forest", rf_space), ("xgboost", xgb_space)]:
        assert [tuple(s.values()) for s in runs[model]] == random.Random(42).sample(space, 20)


def test_rank_uses_unrounded_mae_then_rmse_then_declared_order():
    candidates = [
        {"model": "ridge", "mae": 2.00001, "rmse": 1.0},
        {"model": "random_forest", "mae": 2.0, "rmse": 4.0},
        {"model": "weekly_naive", "mae": 2.0, "rmse": 3.0},
        {"model": "daily_naive", "mae": 2.0, "rmse": 3.0},
    ]
    assert choose_champion(candidates) == "daily_naive"
    trials = [
        {"trial": 2, "pooled_mae": 7, "pooled_rmse": 9},
        {"trial": 1, "pooled_mae": 7, "pooled_rmse": 9},
        {"trial": 3, "pooled_mae": 7, "pooled_rmse": 10},
        {"trial": 4, "pooled_mae": 7.001, "pooled_rmse": 8},
    ]
    assert choose_trial(trials)["trial"] == 1


@pytest.mark.parametrize("model", ["ridge", "random_forest"])
def test_transformers_fit_only_on_training_and_report_all_nullable_indicators(model):
    train = pd.DataFrame(1.0, columns=FEATURE_NAMES, index=range(4))
    train["lag_1"] = [1, 3, np.nan, 9]
    train["weathersit_lag_1"] = [1, 2, 2, 1]
    target = pd.Series([3, 8, 5, 5])
    params = {"alpha": 1} if model == "ridge" else {"n_estimators": 2}
    estimator = fit_model(model, params, train, target)
    prep = estimator.named_steps["preprocess"]
    numeric = prep.named_transformers_["continuous"]
    assert (numeric.named_steps["impute"] if model == "ridge" else numeric).statistics_.max() == 3
    if model == "ridge":
        assert prep.named_transformers_["continuous"].named_steps["scale"].mean_.max() == 4
        category_pipe = prep.named_transformers_["categorical"]
        assert category_pipe.named_steps["impute"].statistics_[-1] == 1
        assert category_pipe.named_steps["encode"].categories_[0].tolist() == [1.0]
    else:
        assert prep.named_transformers_["weather_category"].statistics_ == [1.0]
    out_of_sample = train.iloc[[0]].copy()
    out_of_sample.loc[0, ["lag_1", "lag_2", "weathersit_lag_1"]] = [99, np.nan, 4]
    transformed = prep.transform(out_of_sample)
    assert transformed[0, prep.output_indices_["indicators"]][1] == 1
    train["lag_1"] = np.nan
    with pytest.raises(ValueError, match="Entirely missing training columns"):
        fit_model(model, params, train, target)


@pytest.mark.parametrize("model", MODEL_ORDER)
def test_predictions_causal_and_model_frozen_through_boundary(model):
    hours = pd.date_range("2012-03-20", "2012-04-02", freq="h", name="timestamp")
    observations = pd.DataFrame({
        "cnt": np.arange(len(hours)) % 29 + 1.0,
        **{name: np.ones(len(hours)) for name in WEATHER_COLUMNS},
    }, index=hours)
    boundary = pd.Timestamp("2012-04-01")
    features = build_features(observations, hours)
    fit = hours[(hours >= hours[168]) & (hours < boundary)]
    params = (
        {"alpha": 1} if model == "ridge" else {"n_estimators": 2} if model not in BASELINE_LAGS else {}
    )

    with threadpool_limits(limits=1):
        estimator = fit_model(model, params, features.loc[fit], observations.loc[fit, "cnt"])
        if model == "xgboost":
            assert estimator.get_xgb_params()["n_jobs"] == 1
            assert estimator.get_xgb_params()["device"] == "cpu"
        before = predict_raw(estimator, features.loc[[boundary]])
        changed = observations.copy()
        changed.loc[boundary:, ["cnt", *WEATHER_COLUMNS]] = 30_000
        for stamp in (hours[168], boundary - timedelta(hours=1), boundary):
            reference = predict_raw(estimator, features.loc[[stamp]])
            perturbed = predict_raw(estimator, features_for_hour(changed, stamp))
            np.testing.assert_allclose(perturbed, reference, rtol=1e-6, atol=1e-5)
        following = features_for_hour(changed, boundary + timedelta(hours=1))
        assert following.iloc[0]["lag_1"] == 30_000
        np.testing.assert_array_equal(predict_raw(estimator, features.loc[[boundary]]), before)


def test_missing_or_nonfinite_predictions_fail():
    features = pd.DataFrame({"lag_1": [1, np.nan]})
    with pytest.raises(ValueError, match="one finite value"):
        predict_raw(make_model("persistence", {}), features)


def test_model_selection_does_not_parse_any_december_outcome(monkeypatch, tmp_path):
    raw = (
        ",".join(data.COLUMNS) + "\n"
        "1,2012-11-30,4,1,11,23,0,5,1,1,0.2,0.3,0.5,0.1,0,4,4\n"
        "2,2012-12-01,4,1,12,0,0,6,0,do-not-parse,0.2,0.3,0.5,0.1,0,4,do-not-parse\n"
    ).encode()
    source = tmp_path / "hour.csv"
    source.write_bytes(raw)
    monkeypatch.setattr(data, "HOUR_CSV_SHA256", sha256(raw).hexdigest())
    selection = read_selection_data(source)
    assert selection.grid.index[-1] == pd.Timestamp("2012-11-30 23:00")
    assert selection.grid["cnt"].dropna().tolist() == [4]
    assert selection.features.index.max() < VALIDATION_END


def test_clipped_metrics_peak_and_segments():
    actual = np.array([1.0, 4.0, 5.0])
    prediction = clip_predictions(np.array([-2.0, 4.0, 3.0]))
    assert prediction.tolist() == [0.0, 4.0, 3.0]
    report = benchmark(actual, prediction, weekly_mae=2.0, cutoff=4.0)
    assert report["mae"] == 1.0
    assert report["rmse"] == pytest.approx((5 / 3) ** 0.5)
    assert report["r2"] == pytest.approx(1 - 5 / (26 / 3))
    assert report["wape"] == 0.3
    assert report["improvement_vs_weekly"] == 0.5
    assert report["peak_mae"] == 1.0
    hours = pd.date_range(datetime(2012, 1, 1), periods=3, freq="h")
    segments = segment_scores(hours, actual, prediction, np.array([1, 1, 2]), [2, 3, 4, 5])
    demand = {s["bin"]: s["count"] for s in segments if s["group"] == "demand_band"}
    assert demand == {"below_p25": 1, "p25_p50": 0, "p50_p75": 0, "p75_p90": 1, "p90_plus": 1}
    assert demand_thresholds(pd.Series([0, 100])) == [25, 50, 75, 90]


def test_undefined_metrics_have_reasons():
    zero = np.zeros(3)
    metrics = benchmark(zero, zero, weekly_mae=0.0, cutoff=1.0)
    assert metrics["mae"] == metrics["rmse"] == 0
    assert set(metrics["undefined_reasons"]) == {"r2", "wape", "improvement_vs_weekly", "peak_mae"}
    assert all(metrics[name] is None for name in metrics["undefined_reasons"])
