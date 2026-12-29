from hashlib import sha256

import numpy as np
import pandas as pd
import pytest

from ml.artifacts import verify_freeze, version_id
from ml.evaluation import evaluate_holdout
from ml.models import MODEL_ORDER
from ml.report_checks import assert_prediction_pairs
from ml.splits import ScoreIndex
from scripts.final_evaluation import claim_evaluation


def test_single_scoring_claim_prevents_repeat_and_preserves_original(tmp_path):
    path = tmp_path / "evaluation_run.json"
    claimed = claim_evaluation(path, "a" * 64)
    contents = path.read_bytes()
    assert claimed["status"] == "started"
    with pytest.raises(FileExistsError):
        claim_evaluation(path, "a" * 64)
    assert path.read_bytes() == contents


def test_freeze_mismatch_fails_before_opening_data(tmp_path):
    (tmp_path / "selection.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="Approved selection SHA-256 mismatch"):
        verify_freeze(tmp_path, tmp_path / "unavailable.csv", "a" * 64, tmp_path)


def test_version_uses_full_ordered_payload_hashes():
    a, b, c = "1" * 64, "2" * 64, "3" * 64
    assert version_id(a, b, c) == "bf-v1-" + sha256((a + b + c).encode()).hexdigest()[:12]
    assert version_id(a, b, c) != version_id(b, c, a)
    with pytest.raises(ValueError, match="full lowercase SHA-256"):
        version_id(a, b, c[:12])


def test_holdout_scores_each_frozen_candidate_once_on_one_shared_index():
    class Predictor:
        def __init__(self, values):
            self.values = values
            self.calls = []

        def predict(self, features):
            self.calls.append(features.index.tolist())
            return self.values

    hours = pd.date_range("2012-12-08", periods=3, freq="h")
    sample = ScoreIndex(hours, {"grid_hours": 3, "eligible_hours": 3})
    grid = pd.DataFrame({"cnt": [1, 4, 5], "weathersit": [1, 1, 2]}, index=hours)
    features = pd.DataFrame({"lag_1": [2, 1, 4]}, index=hours)
    models = {name: Predictor([-2, 4, 3]) for name in MODEL_ORDER}
    metrics, segments, predictions = evaluate_holdout(grid, sample, features, models, [2, 3, 4, 5])
    assert_prediction_pairs(predictions, {"test": hours})
    assert [r["model"] for r in metrics] == list(MODEL_ORDER)
    assert all(estimator.calls == [hours.tolist()] for estimator in models.values())
    xgb = predictions.loc[predictions["model"] == "xgboost"]
    assert xgb["raw_prediction"].tolist() == [-2, 4, 3]
    assert xgb["prediction"].tolist() == [0, 4, 3]
    assert xgb["residual"].tolist() == [1, 0, 2]
    assert metrics[-1]["mae"] == 1
    assert sum(row["count"] for row in segments["ridge"] if row["group"] == "hour") == 3
    with pytest.raises(ValueError, match="Duplicate"):
        assert_prediction_pairs(pd.concat([predictions, xgb], ignore_index=True), {"test": hours})
    with pytest.raises(ValueError, match="Incomplete"):
        assert_prediction_pairs(predictions.iloc[:-1], {"test": hours})
    with pytest.raises(ValueError, match="common scoring hours"):
        evaluate_holdout(grid, sample, features.iloc[::-1], models, [2, 3, 4, 5])


def test_nonfinite_holdout_predictions_fail_immediately():
    class Predictor:
        def predict(self, features):
            return [np.nan]

    hours = pd.date_range("2012-12-01", periods=1, freq="h")
    sample = ScoreIndex(hours, {})
    grid = pd.DataFrame({"cnt": [2], "weathersit": [1]}, index=hours)
    with pytest.raises(ValueError, match="one finite value"):
        evaluate_holdout(grid, sample, grid, {name: Predictor() for name in MODEL_ORDER}, [1, 2, 3, 4])
