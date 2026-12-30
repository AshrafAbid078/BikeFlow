from io import BytesIO

import joblib
import numpy as np
import pandas as pd
import pytest
from threadpoolctl import threadpool_limits

from ml.artifacts import pack_model
from ml.explain import (
    ATOL,
    MAX_XGBOOST_NUMERICAL_ADJUSTMENT,
    RTOL,
    ForecastExplainer,
    forecast_row,
    reconcile,
    serving_model,
)
from ml.features import FEATURE_NAMES
from ml.models import fit_model


@pytest.fixture
def fit_examples():
    rng = np.random.default_rng(42)
    frame = pd.DataFrame(rng.uniform(1, 5, size=(24, len(FEATURE_NAMES))), columns=FEATURE_NAMES)
    frame["hour"] = (np.arange(24) % 4).astype(float)
    frame["weathersit_lag_1"] = (1 + np.arange(24) % 3).astype(float)
    frame.loc[[0, 4], "temp_lag_1"] = np.nan
    frame.loc[8, "weathersit_lag_1"] = np.nan
    target = pd.Series(10 + 20 * frame["hour"] + np.arange(24) / 2)
    return frame, target


@pytest.mark.parametrize(("model", "params", "method"), [
    ("persistence", {}, "lag"),
    ("ridge", {"alpha": 0.1}, "ridge"),
    ("random_forest", {"n_estimators": 4, "max_depth": 3}, "shap"),
    ("xgboost", {"n_estimators": 4, "max_depth": 3}, "shap"),
])
def test_grouped_explanations_and_reload_reconcile(fit_examples, model, params, method):
    if method == "shap":
        pytest.importorskip("shap")
    frame, target = fit_examples
    with threadpool_limits(limits=1):
        model_fit = fit_model(model, params, frame, target)
        serving = serving_model(model, model_fit, frame)
        rows = frame.iloc[:10].copy()
        rows.loc[0, "hour"] = 17.0
        raw = serving.raw(rows)
        explanations = ForecastExplainer(serving).rows(rows, raw)
        assert explanations.method == method
        total = explanations.base + explanations.contributions.sum(axis=1) + explanations.numerical
        np.testing.assert_allclose(total, raw, atol=ATOL, rtol=RTOL)
        counts = len(explanations.importance())
        assert counts == (1 if method == "lag" else len(FEATURE_NAMES))
        if method == "lag":
            assert explanations.for_row(0)["contributions"] == [
                {"feature": "lag_1", "value": rows.iloc[0]["lag_1"]},
            ]
        restored = joblib.load(BytesIO(pack_model(serving)))
        check = forecast_row(restored, rows.iloc[[0]])
        assert check["explanation"]["status"] == "available"
        assert check["raw_prediction"] == pytest.approx(raw[0], abs=ATOL, rel=RTOL)
        feature_values = {c["feature"]: c["value"] for c in explanations.for_row(0)["contributions"]}
        for item in check["explanation"]["contributions"]:
            assert item["value"] == pytest.approx(feature_values[item["feature"]], abs=ATOL, rel=RTOL)


def test_xgboost_numerical_adjustment_keeps_original_attributions_and_rejects_discrepancy():
    raw = np.array([8.472787857])
    base = np.array([249.0])
    contributions = np.array([[-180.0, -60.527335372]])
    original = contributions.copy()
    adjustment = reconcile(base, contributions, raw, "xgboost")
    assert adjustment[0] == pytest.approx(0.000123229)
    np.testing.assert_array_equal(contributions, original)
    with pytest.raises(ValueError, match="numerical adjustment bound"):
        reconcile(base, contributions, raw + MAX_XGBOOST_NUMERICAL_ADJUSTMENT * 2, "xgboost")
    with pytest.raises(ValueError, match="does not reconcile"):
        reconcile(base, contributions, raw, "random_forest")


def test_explanation_error_leaves_raw_forecast_and_separate_clipping(fit_examples):
    frame, target = fit_examples
    serving = serving_model("persistence", fit_model("persistence", {}, frame, target), frame)
    features = frame.iloc[[0]].copy()
    features.loc[features.index[0], "lag_1"] = -1.5

    class FailingExplainer:
        def rows(self, features, raw):
            raise ValueError("explanation unavailable")

    valid = forecast_row(serving, features)
    assert valid["raw_prediction"] == -1.5
    assert valid["prediction"] == 0
    assert valid["clip_adjustment"] == 1.5
    assert valid["explanation"]["numerical_adjustment"] == 0.0

    failed = forecast_row(serving, features, FailingExplainer())
    assert {k: v for k, v in failed.items() if k != "explanation"} == {
        k: v for k, v in valid.items() if k != "explanation"
    }
    assert failed["explanation"] == {
        "status": "unavailable", "method": "lag", "base_value": None,
        "numerical_adjustment": None, "contributions": [],
    }
