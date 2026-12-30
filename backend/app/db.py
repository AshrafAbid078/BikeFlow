"""PostgreSQL models, migration readiness and request transactions."""

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from typing import Any
from uuid import UUID

from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Text,
    UniqueConstraint,
    create_engine,
    func,
    select,
)
from sqlalchemy.dialects.postgresql import DOUBLE_PRECISION, JSONB
from sqlalchemy.engine import URL, Engine
from sqlalchemy.exc import DBAPIError, SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from backend.app.config import ROOT
from backend.app.errors import ApiError

LOG = logging.getLogger("uvicorn.error.bikeflow.database")
VERSION_LOCK = 7120428043
REPLAY_KEY = "uq_forecasts_model_target"


class Base(DeclarativeBase):
    pass


class ModelVersion(Base):
    __tablename__ = "model_versions"

    version: Mapped[str] = mapped_column(Text, primary_key=True)
    manifest: Mapped[dict[str, Any]] = mapped_column(JSONB)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ForecastRow(Base):
    __tablename__ = "forecasts"
    __table_args__ = (
        UniqueConstraint("model_version", "target_timestamp", name=REPLAY_KEY),
        CheckConstraint(
            "prediction >= 0 AND prediction < 'Infinity'::double precision",
            name="ck_forecasts_prediction",
        ),
        CheckConstraint(
            "raw_prediction > '-Infinity'::double precision AND raw_prediction < 'Infinity'::double precision",
            name="ck_forecasts_raw_finite",
        ),
        CheckConstraint("issued_at = target_timestamp", name="ck_forecasts_issue_hour"),
        CheckConstraint("historical_mode", name="ck_forecasts_historical_mode"),
        Index("ix_forecasts_target_timestamp", "target_timestamp"),
        Index("ix_forecasts_created_at_id", "created_at", "id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    model_version: Mapped[str] = mapped_column(
        Text, ForeignKey("model_versions.version")
    )
    target_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=False))
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=False))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    raw_prediction: Mapped[float] = mapped_column(DOUBLE_PRECISION)
    prediction: Mapped[float] = mapped_column(DOUBLE_PRECISION)
    explanation: Mapped[dict[str, Any]] = mapped_column(JSONB)
    recent_history: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    historical_mode: Mapped[bool]


def alembic_config() -> Config:
    config = Config(str(ROOT / "backend/alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "backend/alembic"))
    return config


def engine_for(url: URL) -> Engine:
    return create_engine(
        url,
        pool_pre_ping=True,
        pool_timeout=5,
        hide_parameters=True,
        isolation_level="READ COMMITTED",
        connect_args={"connect_timeout": 5},
    )


class Database:
    def __init__(self, engine: Engine, manifest: dict, metrics: dict):
        self.engine = engine
        self.manifest = manifest
        self.metrics = metrics
        self.heads = set(ScriptDirectory.from_config(alembic_config()).get_heads())
        self.registered = False

    def register(self, session: Session) -> None:
        # Registrations from different releases must agree on the dataset even on an empty DB.
        session.execute(select(func.pg_advisory_xact_lock(VERSION_LOCK)))
        versions = session.scalars(select(ModelVersion))
        existing = None
        for version in versions:
            if version.manifest.get("data_sha256") != self.manifest["data_sha256"]:
                LOG.error("bikeflow_check check=history_dataset result=mismatch")
                raise ApiError("MODEL_UNAVAILABLE")
            if version.version == self.manifest["version"]:
                existing = version
        if existing is None:
            session.add(
                ModelVersion(
                    version=self.manifest["version"],
                    manifest=self.manifest,
                    metrics=self.metrics,
                )
            )
        elif existing.manifest != self.manifest or existing.metrics != self.metrics:
            LOG.error("bikeflow_check check=model_version result=collision")
            raise ApiError("MODEL_UNAVAILABLE")
        session.commit()
        self.registered = True

    @contextmanager
    def session(self, *, probe: bool = False) -> Iterator[Session]:
        with Session(self.engine, expire_on_commit=False) as session:
            try:
                heads = set(
                    MigrationContext.configure(session.connection()).get_current_heads()
                )
                if not self.heads or heads != self.heads:
                    LOG.error("bikeflow_check check=migration_revision result=mismatch")
                    raise ApiError("DATABASE_UNAVAILABLE")
                if probe:
                    session.execute(select(ForecastRow).limit(0))
                if (
                    probe
                    or not self.registered
                    or session.scalar(
                        select(ModelVersion.version).where(
                            ModelVersion.version == self.manifest["version"]
                        )
                    )
                    is None
                ):
                    self.register(session)
            except ApiError:
                self.registered = False
                raise
            except SQLAlchemyError as error:
                self.registered = False
                LOG.warning(
                    "bikeflow_check check=database_readiness result=failed kind=%s",
                    type(error).__name__,
                )
                raise ApiError("DATABASE_UNAVAILABLE") from None

            try:
                yield session
            except DBAPIError as error:
                # Availability errors can occur after the readiness check, including during COMMIT.
                state = getattr(error.orig, "sqlstate", "") or ""
                if (
                    error.connection_invalidated
                    or state.startswith("08")
                    or state in {"42P01", "42703", "42501", "57P01", "57P02", "57P03"}
                ):
                    self.registered = False
                    raise ApiError("DATABASE_UNAVAILABLE") from None
                raise
