"""Verified replay inputs, causal inference and observed-data aggregates."""

import logging
from datetime import date, datetime, timedelta
from pathlib import Path
from threading import Lock

import numpy as np
import pandas as pd

from backend.app import schemas as s
from backend.app.errors import ApiError
from backend.app.reports import Reports
from ml.artifacts import json_data, load_trusted_bundle, verify_bundle
from ml.calendar import validate_source_calendar
from ml.data import (
    END,
    ONE_HOUR,
    START,
    hourly_index,
    parse_hour_csv,
    reindex_hourly,
    verify_hour_csv,
)
from ml.explain import ATOL, RTOL, ForecastExplainer, ServingModel, forecast_row
from ml.features import HISTORY_HOURS, features_for_hour
from ml.splits import VALIDATION_END, eligibility

LOG = logging.getLogger("uvicorn.error.bikeflow.replay")
DATA_PERIOD = s.Range(start=START.date(), end=(END - ONE_HOUR).date())
REPLAY_PERIOD = s.Range(start=VALIDATION_END.date(), end=DATA_PERIOD.end)


def checked_period(start: date | None, end: date | None, bounds: s.Range) -> s.Range:
    first = start or bounds.start
    last = end or bounds.end
    if (
        not bounds.start <= first <= bounds.end
        or not bounds.start <= last <= bounds.end
    ):
        raise ApiError("OUT_OF_RANGE")
    if last < first:
        raise ApiError("INVALID_REQUEST")
    return s.Range(start=first, end=last)


class Replay:
    def __init__(
        self,
        observed: pd.DataFrame,
        manifest: dict,
        reports: Reports,
        model: ServingModel,
    ):
        self.observed = observed
        self.manifest = manifest
        self.reports = reports
        self.model = model
        self.grid = reindex_hourly(observed, hourly_index())
        self.status = eligibility(self.grid)
        self.lock = Lock()
        self.explainer: ForecastExplainer | None
        try:
            self.explainer = ForecastExplainer(model)
        except Exception as error:  # noqa: BLE001 - Explanation failure leaves prediction available.
            LOG.warning(
                "bikeflow_check check=explanation_init result=failed kind=%s",
                type(error).__name__,
            )
            self.explainer = None

    @classmethod
    def load(cls, root: Path, data: Path) -> "Replay":
        manifest = verify_bundle(root, data)
        payload = data.read_bytes()
        verify_hour_csv(payload)
        observed = parse_hour_csv(payload)
        validate_source_calendar(observed)
        reports = Reports.load(root, manifest, observed)
        loaded_manifest, model = load_trusted_bundle(root, data)
        if loaded_manifest != manifest:
            raise ValueError("Manifest changed while loading the release")
        # A saved validation probe checks the deserialized estimator against the feature contract.
        probe = json_data(root / "reports/local_explanations.json")["examples"][0]
        timestamp = pd.Timestamp(probe["target_timestamp"])
        row = features_for_hour(observed.loc[observed.index < timestamp], timestamp)
        np.testing.assert_allclose(
            model.raw(row), [probe["raw_prediction"]], atol=ATOL, rtol=RTOL
        )
        return cls(observed, manifest, reports, model)

    @property
    def version(self) -> str:
        return self.manifest["version"]

    def info(self) -> s.DatasetInfo:
        counts = self.observed["cnt"]
        source = self.reports.data_audit["source"]
        return s.DatasetInfo(
            source=source["dataset"],
            source_url=source["url"],
            license=source["license"],
            period=DATA_PERIOD,
            replay=REPLAY_PERIOD,
            observed_hours=len(counts),
            grid_hours=len(self.grid),
            missing_hours=len(self.grid) - len(counts),
            total_rentals=int(counts.sum()),
            mean_hourly_rentals=float(counts.mean()),
            peak_hour=int(counts.groupby(counts.index.hour).mean().idxmax()),
        )

    def eligible(self, requested: date) -> list[datetime]:
        period = checked_period(requested, requested, REPLAY_PERIOD)
        day = self.status.loc[period.start.isoformat()]
        return list(day.index[day.eq("eligible")].to_pydatetime())

    def check_target(self, target: datetime) -> None:
        checked_period(target.date(), target.date(), REPLAY_PERIOD)
        state = self.status.at[target]
        if state == "missing_target":
            raise ApiError("TARGET_UNAVAILABLE")
        if state == "missing_required_lag":
            raise ApiError("INSUFFICIENT_HISTORY")

    def feature_row(self, target: datetime) -> pd.DataFrame:
        # Both callers of the feature builder and the model see only completed hours.
        stamp = pd.Timestamp(target)
        start = stamp - timedelta(hours=HISTORY_HOURS)
        past = self.grid.loc[(self.grid.index >= start) & (self.grid.index < stamp)]
        return features_for_hour(past, stamp)

    def predict(self, target: datetime) -> dict:
        row = self.feature_row(target)
        with self.lock:
            result = forecast_row(self.model, row, self.explainer)
        if result["explanation"]["status"] == "unavailable":
            LOG.warning("bikeflow_check check=local_explanation result=unavailable")
        recent = self.grid.loc[target - timedelta(hours=48) : target - ONE_HOUR, "cnt"]
        result["recent_history"] = [
            s.Observation(
                timestamp=stamp.to_pydatetime(),
                count=None if pd.isna(count) else int(count),
            ).model_dump(mode="json")
            for stamp, count in recent.items()
        ]
        return result

    def analytics(self, query: s.AnalyticsQuery) -> s.Analytics:
        period = checked_period(query.start, query.end, DATA_PERIOD)
        rows = self.observed.loc[period.start.isoformat() : period.end.isoformat()]
        if query.season is not None:
            rows = rows.loc[rows["season"].eq(query.season)]
        if query.weather is not None:
            rows = rows.loc[rows["weathersit"].eq(query.weather)]
        counts = rows["cnt"]
        days = pd.date_range(period.start, period.end, freq="D").date
        daily = aggregates(counts, counts.index.date)
        hourly = aggregates(counts, counts.index.hour)
        heatmap = aggregates(counts, [counts.index.dayofweek, counts.index.hour])
        seasons = aggregates(counts, rows["season"])
        weather = aggregates(counts, rows["weathersit"])
        empty = {
            "observed_hours": 0,
            "total_rentals": None,
            "mean_hourly_rentals": None,
        }
        return s.Analytics(
            period=period,
            season=query.season,
            weather=query.weather,
            observed_hours=len(rows),
            daily=[s.Daily(date=day, **daily.get(day, empty)) for day in days],
            hourly=[
                s.Hourly(hour=hour, **hourly.get(hour, empty)) for hour in range(24)
            ],
            heatmap=[
                s.Heatmap(weekday=day, hour=hour, **heatmap.get((day, hour), empty))
                for day in range(7)
                for hour in range(24)
            ],
            by_season=[
                s.Seasonal(season=season, **seasons.get(season, empty))
                for season in range(1, 5)
            ],
            by_weather=[
                s.Weather(weather=kind, **weather.get(kind, empty))
                for kind in range(1, 5)
            ],
        )


def aggregates(counts: pd.Series, groupers) -> dict:
    groups = counts.groupby(groupers).agg(["size", "sum", "mean"])
    return {
        key: {
            "observed_hours": int(size),
            "total_rentals": int(total),
            "mean_hourly_rentals": float(mean),
        }
        for key, size, total, mean in groups.itertuples()
    }
