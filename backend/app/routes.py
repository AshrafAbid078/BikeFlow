"""Thin HTTP endpoints for the versioned BikeFlow contract."""

import json
import re
from collections.abc import Iterator
from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app import forecasts
from backend.app import schemas as s
from backend.app.db import Database, ModelVersion
from backend.app.errors import ApiError, ErrorEnvelope
from backend.app.replay import Replay
from backend.app.reports import Reports
from ml.artifacts import verify_bundle

MAX_FORECAST_BODY = 4096
COMMON_ERRORS: dict[int | str, dict[str, Any]] = {
    422: {"model": ErrorEnvelope},
    500: {"model": ErrorEnvelope},
    503: {"model": ErrorEnvelope},
}
router = APIRouter(prefix="/api/v1", responses=COMMON_ERRORS)


def replay_for(request: Request) -> Replay:
    replay = request.app.state.replay
    if replay is None:
        raise ApiError("MODEL_UNAVAILABLE")
    return replay


def database_for(request: Request) -> Database:
    replay_for(request)
    database = request.app.state.database
    if database is None:
        raise ApiError("DATABASE_UNAVAILABLE")
    return database


def get_session(request: Request) -> Iterator[Session]:
    with database_for(request).session() as session:
        yield session


def no_query(request: Request) -> None:
    if request.query_params:
        raise ApiError("INVALID_REQUEST")


def unique_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Repeated JSON field")
    return result


async def forecast_target(request: Request) -> datetime:
    if (
        request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
        != "application/json"
    ):
        raise ApiError("INVALID_REQUEST")
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_FORECAST_BODY:
            raise ApiError("INVALID_REQUEST")
        body.extend(chunk)
    try:
        data = s.CreateForecast.model_validate(
            json.loads(body.decode("utf-8"), object_pairs_hook=unique_keys)
        )
    except (ValueError, RecursionError, ValidationError):
        raise ApiError("INVALID_REQUEST") from None
    if not re.fullmatch(s.HOUR_PATTERN, data.target_timestamp):
        raise ApiError("INVALID_TIMESTAMP")
    try:
        return datetime.fromisoformat(data.target_timestamp)
    except ValueError:
        raise ApiError("INVALID_TIMESTAMP") from None


CurrentReplay = Annotated[Replay, Depends(replay_for)]
DBSession = Annotated[Session, Depends(get_session)]
DatabaseCheck = [Depends(get_session)]
NoQuery = [Depends(no_query)]


@router.get("/dataset/info", dependencies=NoQuery + DatabaseCheck)
def dataset_info(replay: CurrentReplay) -> s.DatasetInfo:
    return replay.info()


@router.get("/forecast/eligible", dependencies=DatabaseCheck)
def eligible(
    query: Annotated[s.EligibleQuery, Query()], replay: CurrentReplay
) -> s.Page[s.Hour]:
    hours = replay.eligible(query.date)
    offset = (query.page - 1) * query.page_size
    return s.Page[s.Hour](
        items=hours[offset : offset + query.page_size],
        page=query.page,
        page_size=query.page_size,
        total=len(hours),
    )


@router.post(
    "/forecasts",
    status_code=201,
    dependencies=NoQuery,
    responses={200: {"model": s.Forecast}, 429: {"model": ErrorEnvelope}},
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {"schema": s.CreateForecast.model_json_schema()},
            },
        }
    },
)
def create_forecast(
    target: Annotated[datetime, Depends(forecast_target)],
    replay: CurrentReplay,
    session: DBSession,
    response: Response,
) -> s.Forecast:
    result, created = forecasts.create_forecast(session, replay, target)
    response.status_code = 201 if created else 200
    return result


@router.get("/forecasts")
def history(
    query: Annotated[s.HistoryQuery, Query()], session: DBSession
) -> s.Page[s.Summary]:
    return forecasts.history(session, query)


@router.get(
    "/forecasts/{id}", dependencies=NoQuery, responses={404: {"model": ErrorEnvelope}}
)
def forecast_detail(id: UUID, session: DBSession) -> s.Forecast:
    return forecasts.snapshot(forecasts.get_forecast(session, id))


@router.get(
    "/forecasts/{id}/actual",
    dependencies=NoQuery,
    responses={404: {"model": ErrorEnvelope}},
)
def actual(id: UUID, session: DBSession, replay: CurrentReplay) -> s.Actual:
    row = forecasts.get_forecast(session, id)
    count = int(replay.observed.at[row.target_timestamp, "cnt"])
    return s.Actual(
        forecast_id=id,
        target_timestamp=row.target_timestamp,
        actual=count,
        absolute_error=abs(count - row.prediction),
    )


@router.get("/analytics", dependencies=DatabaseCheck)
def analytics(
    query: Annotated[s.AnalyticsQuery, Query()], replay: CurrentReplay
) -> s.Analytics:
    return replay.analytics(query)


@router.get("/models", dependencies=NoQuery)
def models(session: DBSession, replay: CurrentReplay) -> s.Models:
    versions = list(
        session.scalars(
            select(ModelVersion.version).order_by(
                ModelVersion.created_at.desc(), ModelVersion.version
            )
        )
    )
    return s.Models.model_validate(
        {**replay.reports.models.model_dump(), "versions": versions}
    )


@router.get("/models/{version}/evaluation", responses={404: {"model": ErrorEnvelope}})
def evaluate(
    version: s.Version,
    query: Annotated[s.EvaluationQuery, Query()],
    replay: CurrentReplay,
    session: DBSession,
    request: Request,
) -> s.Evaluation:
    if version == replay.version:
        return replay.reports.evaluation(query)
    row = session.get(ModelVersion, version)
    root = request.app.state.settings.artifacts / "archive" / version
    if row is None or not root.is_dir():
        raise ApiError("NOT_FOUND")
    try:
        manifest = verify_bundle(root, request.app.state.settings.data)
        if manifest != row.manifest:
            raise ValueError("Archived manifest does not match the registered release")
        archive = Reports.load(root, manifest, replay.observed)
        if archive.metrics != row.metrics:
            raise ValueError("Archived metrics do not match the registered release")
    except (OSError, ValueError, KeyError, TypeError):
        raise ApiError("MODEL_UNAVAILABLE") from None
    return archive.evaluation(query)
