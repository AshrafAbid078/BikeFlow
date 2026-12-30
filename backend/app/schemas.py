"""Validated request and response shapes for API v1."""

import re
from datetime import UTC, date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, PlainSerializer

VERSION_PATTERN = r"^bf-v1-[0-9a-f]{12}$"
HOUR_PATTERN = r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:00:00$"
Version = Annotated[str, Field(pattern=VERSION_PATTERN)]
Model = Literal[
    "persistence", "daily_naive", "weekly_naive", "ridge", "random_forest", "xgboost"
]
Split = Literal["validation", "test"]
Method = Literal["shap", "ridge", "lag"]
Hour = Annotated[
    datetime, PlainSerializer(lambda value: value.isoformat(timespec="seconds"))
]
Instant = Annotated[
    datetime,
    PlainSerializer(
        lambda value: value.astimezone(UTC).isoformat().replace("+00:00", "Z")
    ),
]


def parse_date(value: str) -> date:
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Expected YYYY-MM-DD")
    return date.fromisoformat(value)


def parse_integer(value: int | str) -> int:
    if isinstance(value, int):
        return value
    if not re.fullmatch(r"[0-9]+", value):
        raise ValueError("Expected an integer")
    return int(value)


QueryDate = Annotated[date, BeforeValidator(parse_date)]
PageNumber = Annotated[int, Field(ge=1), BeforeValidator(parse_integer)]
PageSize = Annotated[int, Field(ge=1, le=100), BeforeValidator(parse_integer)]
Category = Annotated[int, Field(ge=1, le=4), BeforeValidator(parse_integer)]


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Health(Schema):
    status: Literal["ok"] = "ok"


class Ready(Schema):
    status: Literal["ready"] = "ready"


class Range(Schema):
    start: date
    end: date


class PageQuery(Schema):
    page: PageNumber = 1
    page_size: PageSize = 25


class EligibleQuery(PageQuery):
    date: QueryDate


class HistoryQuery(PageQuery):
    start: QueryDate | None = None
    end: QueryDate | None = None
    model_version: Version | None = None


class AnalyticsQuery(Schema):
    start: QueryDate | None = None
    end: QueryDate | None = None
    season: Category | None = None
    weather: Category | None = None


class EvaluationQuery(Schema):
    split: Split = "test"
    model: Model | None = None


class CreateForecast(Schema):
    target_timestamp: Annotated[
        str, Field(strict=True, description="Dataset-local YYYY-MM-DDTHH:00:00")
    ]


class Page[T](Schema):
    items: list[T]
    page: int
    page_size: int
    total: int


class DatasetInfo(Schema):
    source: str
    source_url: str
    license: str
    historical_mode: Literal[True] = True
    period: Range
    replay: Range
    observed_hours: int
    grid_hours: int
    missing_hours: int
    total_rentals: int
    mean_hourly_rentals: float
    peak_hour: int
    units: Literal["rentals/hour"] = "rentals/hour"


class Summary(Schema):
    forecast_id: UUID
    target_timestamp: Hour
    issued_at: Hour
    created_at: Instant
    prediction: float
    model_version: Version
    historical_mode: Literal[True] = True
    units: Literal["rentals/hour"] = "rentals/hour"


class Observation(Schema):
    timestamp: Hour
    count: int | None


class Contribution(Schema):
    feature: str
    value: float


class Explanation(Schema):
    status: Literal["available", "unavailable"]
    method: Method
    base_value: float | None
    numerical_adjustment: float | None
    contributions: list[Contribution]


class Forecast(Summary):
    raw_prediction: float
    clip_adjustment: float
    explanation: Explanation
    recent_history: Annotated[list[Observation], Field(min_length=48, max_length=48)]


class Actual(Schema):
    forecast_id: UUID
    target_timestamp: Hour
    actual: int
    absolute_error: float
    units: Literal["rentals/hour"] = "rentals/hour"


class Aggregate(Schema):
    observed_hours: int
    total_rentals: int | None
    mean_hourly_rentals: float | None


class Daily(Aggregate):
    date: date


class Hourly(Aggregate):
    hour: int


class Heatmap(Aggregate):
    weekday: int
    hour: int


class Seasonal(Aggregate):
    season: int


class Weather(Aggregate):
    weather: int


class Analytics(Schema):
    period: Range
    season: int | None
    weather: int | None
    observed_hours: int
    daily: list[Daily]
    hourly: list[Hourly]
    heatmap: list[Heatmap]
    by_season: list[Seasonal]
    by_weather: list[Weather]


class Coverage(Schema):
    split: Split
    grid_hours: int
    observed_hours: int
    eligible_hours: int
    excluded_target: int
    excluded_lag: int
    coverage: float


class Benchmark(Schema):
    split: Split
    model: Model
    mae: float
    rmse: float
    r2: float | None
    wape: float | None
    improvement_vs_weekly: float | None
    peak_mae: float | None
    undefined_reasons: dict[str, str]


class Models(Schema):
    active_version: Version
    versions: list[Version]
    champion: Model
    train: Range
    validation: Range
    test: Range
    peak_cutoff: float
    coverage: list[Coverage]
    benchmarks: list[Benchmark]


class Point(Schema):
    target_timestamp: Hour
    actual: int
    prediction: float
    residual: float


class Segment(Schema):
    group: Literal["hour", "day_type", "weather", "demand_band"]
    bin: str
    count: int
    mae: float | None


class Importance(Schema):
    feature: str
    mean_abs_contribution: float


class Global(Schema):
    model: Model
    reference: Range
    method: Method
    importance: list[Importance]


class Evaluation(Schema):
    version: Version
    split: Split
    model: Model
    points: list[Point]
    segments: list[Segment]
    global_importance: Global | None
