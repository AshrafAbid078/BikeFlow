"""Chronological partitions and one model-independent replay eligibility index."""

from dataclasses import dataclass
from datetime import datetime, timedelta

import pandas as pd

from ml.data import END, START, TRAIN_END
from ml.features import HISTORY_HOURS, REQUIRED_LAGS

VALIDATION_END = datetime(2012, 12, 1)
PARTITIONS = {
    "train": (START, TRAIN_END),
    "validation": (TRAIN_END, VALIDATION_END),
    "test": (VALIDATION_END, END),
}
FOLD_BOUNDARIES = (
    datetime(2012, 4, 1), datetime(2012, 6, 1), datetime(2012, 8, 1), TRAIN_END,
)
FOLDS = tuple(zip(FOLD_BOUNDARIES[:-1], FOLD_BOUNDARIES[1:], strict=True))


@dataclass(frozen=True)
class ScoreIndex:
    timestamps: pd.DatetimeIndex
    coverage: dict


def target_presence(grid: pd.DataFrame) -> pd.Series:
    return grid["source_row"] & grid["cnt"].notna()


def fit_index(grid: pd.DataFrame, end: datetime) -> pd.DatetimeIndex:
    first = START + timedelta(hours=HISTORY_HOURS)
    return grid.index[(grid.index >= first) & (grid.index < end) & target_presence(grid)]


def eligibility(grid: pd.DataFrame) -> pd.Series:
    """Distinguish missing target and missing required history in priority order."""
    present = target_presence(grid)
    lags_present = present.copy()
    for lag in REQUIRED_LAGS:
        lags_present &= present.shift(lag, fill_value=False)
    status = pd.Series("eligible", index=grid.index)
    status.loc[~lags_present] = "missing_required_lag"
    status.loc[~present] = "missing_target"
    return status


def score_index(status: pd.Series, start: datetime, end: datetime) -> ScoreIndex:
    partition = status.loc[(status.index >= start) & (status.index < end)]
    hours = partition.index[partition == "eligible"]
    if hours.empty:
        raise ValueError(f"No eligible scoring hours from {start.isoformat()} to {end.isoformat()}")
    missing_target = int((partition == "missing_target").sum())
    missing_lag = int((partition == "missing_required_lag").sum())
    return ScoreIndex(
        hours,
        {
            "grid_hours": len(partition),
            "observed_hours": len(partition) - missing_target,
            "eligible_hours": len(hours),
            "excluded_target": missing_target,
            "excluded_lag": missing_lag,
            "coverage": len(hours) / len(partition),
        },
    )


def split_specification() -> dict:
    return {
        "partitions": {
            name: {"start": start.isoformat(), "end_exclusive": end.isoformat()}
            for name, (start, end) in PARTITIONS.items()
        },
        "folds": [
            {
                "fold": i,
                "fit_start": START.isoformat(),
                "fit_end_exclusive": start.isoformat(),
                "score_start": start.isoformat(),
                "score_end_exclusive": end.isoformat(),
            }
            for i, (start, end) in enumerate(FOLDS, start=1)
        ],
        "eligibility": {
            "fit_warmup_hours": HISTORY_HOURS,
            "required_lags_hours": list(REQUIRED_LAGS),
            "exclusion_order": ["missing_target", "missing_required_lag"],
            "coverage_denominator": "grid_hours",
        },
    }
