"""Count-scale explanations for a frozen BikeFlow champion."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from ml.features import FEATURE_NAMES
from ml.metrics import clip_predictions
from ml.models import BASELINE_LAGS, predict_raw

ATOL = 1e-5
RTOL = 1e-6
MAX_XGBOOST_NUMERICAL_ADJUSTMENT = 0.002


@dataclass
class ServingModel:
    model_id: str
    estimator: object
    ridge_fit_mean: np.ndarray | None = None

    def raw(self, features: pd.DataFrame) -> np.ndarray:
        if tuple(features.columns) != FEATURE_NAMES or not all(t == "float64" for t in features.dtypes):
            raise ValueError("Feature names, order or types differ from the frozen contract")
        return predict_raw(self.estimator, features)


def serving_model(model_id: str, fitted, fit_rows: pd.DataFrame) -> ServingModel:
    mean = None
    if model_id == "ridge":
        mean = fitted.named_steps["preprocess"].transform(fit_rows).mean(axis=0)
    return ServingModel(model_id, fitted, mean)


def explanation_method(model_id: str) -> str:
    if model_id in BASELINE_LAGS:
        return "lag"
    return "ridge" if model_id == "ridge" else "shap"


def ensure_reconciled(reconstructed: np.ndarray, raw: np.ndarray) -> None:
    if not np.isclose(reconstructed, raw, atol=ATOL, rtol=RTOL).all():
        raise ValueError("Explanation does not reconcile to the raw prediction")


def reconcile(base: np.ndarray, contributions: np.ndarray, raw: np.ndarray, model_id: str) -> np.ndarray:
    """Keep XGBoost's bounded float32 difference separate from feature effects."""
    total = base + contributions.sum(axis=1)
    if not np.isfinite(total).all():
        raise ValueError("Explanation contains nonfinite values")
    if model_id == "xgboost":
        adjustment = raw - total
        if (np.abs(adjustment) > MAX_XGBOOST_NUMERICAL_ADJUSTMENT).any():
            raise ValueError("XGBoost explanation exceeds the numerical adjustment bound")
    else:
        adjustment = np.zeros(len(raw))
    ensure_reconciled(total + adjustment, raw)
    return adjustment


def transformed_groups(preprocessor) -> list[str]:
    """Map each fitted Ridge or Random Forest column back to its source input."""
    groups = []
    for name, transformer, columns in preprocessor.transformers_:
        if name == "remainder":
            continue
        if name == "categorical":
            widths = [len(levels) for levels in transformer.named_steps["encode"].categories_]
            groups.extend(field for field, width in zip(columns, widths, strict=True) for _ in range(width))
        else:
            groups.extend(columns)
    return groups


def group_contributions(values: np.ndarray, transformed_names: list[str]) -> np.ndarray:
    if values.ndim != 2 or values.shape[1] != len(transformed_names):
        raise ValueError("Attribution column count differs from the fitted preprocessing")
    inputs = {name: i for i, name in enumerate(FEATURE_NAMES)}
    grouped = np.zeros((len(values), len(FEATURE_NAMES)))
    for column, name in enumerate(transformed_names):
        grouped[:, inputs[name]] += values[:, column]
    return grouped


@dataclass
class Explanations:
    method: str
    features: tuple[str, ...]
    base: np.ndarray
    contributions: np.ndarray
    numerical: np.ndarray

    def for_row(self, i: int) -> dict:
        ranked = sorted(
            zip(self.features, self.contributions[i], strict=True),
            key=lambda item: (-abs(item[1]), item[0]),
        )
        return {
            "status": "available", "method": self.method, "base_value": float(self.base[i]),
            "numerical_adjustment": float(self.numerical[i]),
            "contributions": [{"feature": name, "value": float(value)} for name, value in ranked],
        }

    def importance(self) -> list[dict]:
        ranked = sorted(
            zip(self.features, np.abs(self.contributions).mean(axis=0), strict=True),
            key=lambda item: (-item[1], item[0]),
        )
        return [{"feature": name, "mean_abs_contribution": float(value)} for name, value in ranked]


class ForecastExplainer:
    def __init__(self, serving: ServingModel):
        self.serving = serving
        self.method = explanation_method(serving.model_id)
        self.preprocessor = None
        self.names = list(FEATURE_NAMES)
        estimator = serving.estimator
        if self.method == "lag":
            self.names = [BASELINE_LAGS[serving.model_id]]
        elif serving.model_id in {"ridge", "random_forest"}:
            self.preprocessor = estimator.named_steps["preprocess"]
            self.names = transformed_groups(self.preprocessor)
            estimator = estimator.named_steps["regressor"]
        self.estimator = estimator
        if self.method == "shap":
            from shap import TreeExplainer

            self.tree = TreeExplainer(estimator, model_output="raw", feature_perturbation="tree_path_dependent")

    def rows(self, features: pd.DataFrame, raw: np.ndarray) -> Explanations:
        matrix = self.preprocessor.transform(features) if self.preprocessor is not None else features
        if self.method == "lag":
            values = features[self.names].to_numpy(dtype=float)
            base = np.zeros(len(features))
        elif self.method == "ridge":
            mean = self.serving.ridge_fit_mean
            if mean is None:
                raise ValueError("Ridge explanation requires the fitted reference mean")
            coefficients = self.estimator.coef_
            values = (matrix - mean) * coefficients
            base = np.full(len(features), self.estimator.intercept_ + coefficients @ mean)
        else:
            values = np.asarray(self.tree.shap_values(matrix, check_additivity=False), dtype=float)
            base = np.full(len(features), float(np.asarray(self.tree.expected_value).item()))
        if self.method == "lag":
            names = tuple(self.names)
        else:
            values = group_contributions(values, self.names)
            names = FEATURE_NAMES
        adjustment = reconcile(base, values, raw, self.serving.model_id)
        return Explanations(self.method, names, base, values, adjustment)


def forecast_row(serving: ServingModel, features: pd.DataFrame, explainer=None) -> dict:
    """Return one count and a best-effort explanation without hiding prediction errors."""
    if len(features) != 1:
        raise ValueError("A local forecast requires one feature row")
    raw = serving.raw(features)
    prediction = clip_predictions(raw)[0]
    try:
        engine = explainer if explainer is not None else ForecastExplainer(serving)
        detail = engine.rows(features, raw).for_row(0)
    except Exception:
        detail = {
            "status": "unavailable", "method": explanation_method(serving.model_id),
            "base_value": None, "numerical_adjustment": None, "contributions": [],
        }
    return {
        "raw_prediction": float(raw[0]), "prediction": float(prediction),
        "clip_adjustment": float(prediction - raw[0]), "explanation": detail,
    }
