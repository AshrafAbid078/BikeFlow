"""Build the six predeclared forecasting experiments."""

from dataclasses import dataclass
from itertools import product
import json
import random

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import MissingIndicator, SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBRegressor

from ml.features import FEATURE_NAMES, NULLABLE_FEATURES

SEED = 42
TRIALS_PER_MODEL = 20
BASELINE_LAGS = {"persistence": "lag_1", "daily_naive": "lag_24", "weekly_naive": "lag_168"}
LEARNED_MODELS = ("ridge", "random_forest", "xgboost")
MODEL_ORDER = (*BASELINE_LAGS, *LEARNED_MODELS)
CATEGORIES = ("hour", "weekday", "month", "season", "weathersit_lag_1")
FLAGS = ("holiday", "working_day", "weekend")
CONTINUOUS = tuple(name for name in FEATURE_NAMES if name not in (*CATEGORIES, *FLAGS))
TREE_SPACES = {
    "random_forest": {
        "n_estimators": (100, 200),
        "max_depth": (8, 16, None),
        "min_samples_leaf": (1, 3, 8),
        "max_features": (0.6, 1.0),
    },
    "xgboost": {
        "n_estimators": (100, 250),
        "max_depth": (3, 5, 7),
        "learning_rate": (0.03, 0.1),
        "subsample": (0.8, 1.0),
        "colsample_bytree": (0.8, 1.0),
    },
}


@dataclass(frozen=True)
class LagPredictor:
    feature: str

    def predict(self, features: pd.DataFrame) -> np.ndarray:
        return features[self.feature].to_numpy(dtype=float)


def trial_configurations() -> dict[str, list[dict]]:
    result = {"ridge": [{"alpha": 10 ** (-4 + 8 * i / 19)} for i in range(TRIALS_PER_MODEL)]}
    for model, space in TREE_SPACES.items():
        ordered = [dict(zip(space, point, strict=True)) for point in product(*space.values())]
        result[model] = random.Random(SEED).sample(ordered, TRIALS_PER_MODEL)
    return result


def make_model(model: str, settings: dict):
    if model in BASELINE_LAGS:
        return LagPredictor(BASELINE_LAGS[model])
    if model == "ridge":
        categorical = Pipeline([
            ("impute", SimpleImputer(strategy="most_frequent")),
            ("encode", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ])
        numeric = Pipeline([
            ("impute", SimpleImputer(strategy="median")),
            ("scale", StandardScaler()),
        ])
        prep = ColumnTransformer([
            ("continuous", numeric, list(CONTINUOUS)),
            ("categorical", categorical, list(CATEGORIES)),
            ("flags", "passthrough", list(FLAGS)),
            ("indicators", MissingIndicator(features="all"), list(NULLABLE_FEATURES)),
        ])
        return Pipeline([("preprocess", prep), ("regressor", Ridge(**settings))])
    if model == "random_forest":
        continuous = [x for x in NULLABLE_FEATURES if x != "weathersit_lag_1"]
        known = [x for x in FEATURE_NAMES if x not in NULLABLE_FEATURES]
        prep = ColumnTransformer([
            ("continuous", SimpleImputer(strategy="median"), continuous),
            ("weather_category", SimpleImputer(strategy="most_frequent"), ["weathersit_lag_1"]),
            ("calendar", "passthrough", known),
            ("indicators", MissingIndicator(features="all"), list(NULLABLE_FEATURES)),
        ])
        regressor = RandomForestRegressor(
            criterion="squared_error", n_jobs=1, random_state=SEED, **settings
        )
        return Pipeline([("preprocess", prep), ("regressor", regressor)])
    if model == "xgboost":
        return XGBRegressor(
            objective="reg:squarederror", device="cpu", tree_method="hist",
            n_jobs=1, random_state=SEED, **settings
        )
    raise ValueError(f"Unknown experiment: {model}")


def fit_model(model: str, settings: dict, features: pd.DataFrame, target: pd.Series):
    estimator = make_model(model, settings)
    if model in BASELINE_LAGS:
        return estimator
    if model in {"ridge", "random_forest"} and features.isna().all().any():
        absent = features.columns[features.isna().all()].tolist()
        raise ValueError(f"Entirely missing training columns for {model}: {absent}")
    return estimator.fit(features, target.to_numpy(dtype=float))


def predict_raw(estimator, features: pd.DataFrame) -> np.ndarray:
    values = np.asarray(estimator.predict(features), dtype=float)
    if values.shape != (len(features),) or not np.isfinite(values).all():
        raise ValueError("Predictor must return one finite value per scoring timestamp")
    return values


def preprocessing_specification() -> dict:
    return {
        "ridge": {
            "median_and_standard_scale": list(CONTINUOUS),
            "most_frequent_and_one_hot": list(CATEGORIES),
            "unknown_category": "ignore",
            "passthrough": list(FLAGS),
            "missing_indicators": list(NULLABLE_FEATURES),
        },
        "random_forest": {
            "median": [name for name in NULLABLE_FEATURES if name != "weathersit_lag_1"],
            "most_frequent": ["weathersit_lag_1"],
            "passthrough": [name for name in FEATURE_NAMES if name not in NULLABLE_FEATURES],
            "missing_indicators": list(NULLABLE_FEATURES),
        },
        "xgboost": {"passthrough": list(FEATURE_NAMES), "native_missing_values": True},
    }


def fitted_parameters(model: str, estimator) -> dict:
    if model in BASELINE_LAGS:
        return {"feature": estimator.feature}
    if model == "xgboost":
        wrapper = estimator.get_params(deep=False)
        wrapper["missing"] = "NaN"
        return {
            "estimator": wrapper,
            "booster": json.loads(estimator.get_booster().save_config()),
        }
    return {"estimator": estimator.named_steps["regressor"].get_params(deep=False)}
