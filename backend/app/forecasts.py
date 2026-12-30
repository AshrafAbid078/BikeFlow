"""Store complete replay forecasts and read their original snapshots."""

from datetime import datetime, time, timedelta
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from backend.app import schemas as s
from backend.app.db import REPLAY_KEY, ForecastRow
from backend.app.errors import ApiError
from backend.app.replay import REPLAY_PERIOD, Replay, checked_period


def summary(row: ForecastRow) -> s.Summary:
    return s.Summary.model_validate(
        {
            "forecast_id": row.id,
            "model_version": row.model_version,
            "target_timestamp": row.target_timestamp,
            "issued_at": row.issued_at,
            "created_at": row.created_at,
            "prediction": row.prediction,
            "historical_mode": row.historical_mode,
        }
    )


def snapshot(row: ForecastRow) -> s.Forecast:
    return s.Forecast(
        **summary(row).model_dump(),
        raw_prediction=row.raw_prediction,
        clip_adjustment=row.prediction - row.raw_prediction,
        explanation=s.Explanation.model_validate(row.explanation),
        recent_history=[
            s.Observation.model_validate(item) for item in row.recent_history
        ],
    )


def get_forecast(session: Session, forecast_id: UUID) -> ForecastRow:
    row = session.get(ForecastRow, forecast_id)
    if row is None:
        raise ApiError("NOT_FOUND")
    return row


def create_forecast(
    session: Session, replay: Replay, target: datetime
) -> tuple[s.Forecast, bool]:
    replay.check_target(target)
    lookup = select(ForecastRow).where(
        ForecastRow.model_version == replay.version,
        ForecastRow.target_timestamp == target,
    )
    previous = session.scalar(lookup)
    if previous is not None:
        return snapshot(previous), False

    result = replay.predict(target)
    request = (
        insert(ForecastRow)
        .values(
            id=uuid4(),
            model_version=replay.version,
            target_timestamp=target,
            issued_at=target,
            raw_prediction=result["raw_prediction"],
            prediction=result["prediction"],
            explanation=result["explanation"],
            recent_history=result["recent_history"],
            historical_mode=True,
        )
        .on_conflict_do_nothing(constraint=REPLAY_KEY)
        .returning(ForecastRow)
    )
    row = session.scalar(request)
    if row is None:
        # READ COMMITTED takes a new snapshot after the conflicting writer has committed.
        winner = session.scalars(lookup).one()
        return snapshot(winner), False
    saved = snapshot(row)
    session.commit()
    return saved, True


def history(session: Session, query: s.HistoryQuery) -> s.Page[s.Summary]:
    period = checked_period(query.start, query.end, REPLAY_PERIOD)
    start = datetime.combine(period.start, time.min)
    end = datetime.combine(period.end + timedelta(days=1), time.min)
    matched = select(ForecastRow).where(
        ForecastRow.target_timestamp >= start, ForecastRow.target_timestamp < end
    )
    if query.model_version is not None:
        matched = matched.where(ForecastRow.model_version == query.model_version)
    total = session.scalar(select(func.count()).select_from(matched.subquery())) or 0
    offset = (query.page - 1) * query.page_size
    items = []
    if offset < total:
        rows = session.scalars(
            matched.order_by(ForecastRow.created_at.desc(), ForecastRow.id.desc())
            .offset(offset)
            .limit(query.page_size)
        )
        items = [summary(row) for row in rows]
    return s.Page[s.Summary](
        items=items, page=query.page, page_size=query.page_size, total=total
    )
