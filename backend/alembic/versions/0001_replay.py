"""Create immutable model records and forecast snapshots."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001_replay"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "model_versions",
        sa.Column("version", sa.Text(), primary_key=True),
        sa.Column("manifest", postgresql.JSONB(), nullable=False),
        sa.Column("metrics", postgresql.JSONB(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_table(
        "forecasts",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "model_version",
            sa.Text(),
            sa.ForeignKey("model_versions.version"),
            nullable=False,
        ),
        sa.Column("target_timestamp", sa.DateTime(timezone=False), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=False), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("raw_prediction", postgresql.DOUBLE_PRECISION(), nullable=False),
        sa.Column("prediction", postgresql.DOUBLE_PRECISION(), nullable=False),
        sa.Column("explanation", postgresql.JSONB(), nullable=False),
        sa.Column("recent_history", postgresql.JSONB(), nullable=False),
        sa.Column("historical_mode", sa.Boolean(), nullable=False),
        sa.UniqueConstraint(
            "model_version", "target_timestamp", name="uq_forecasts_model_target"
        ),
        sa.CheckConstraint(
            "prediction >= 0 AND prediction < 'Infinity'::double precision",
            name="ck_forecasts_prediction",
        ),
        sa.CheckConstraint(
            "raw_prediction > '-Infinity'::double precision AND raw_prediction < 'Infinity'::double precision",
            name="ck_forecasts_raw_finite",
        ),
        sa.CheckConstraint(
            "issued_at = target_timestamp", name="ck_forecasts_issue_hour"
        ),
        sa.CheckConstraint("historical_mode", name="ck_forecasts_historical_mode"),
    )
    op.create_index("ix_forecasts_target_timestamp", "forecasts", ["target_timestamp"])
    op.create_index("ix_forecasts_created_at_id", "forecasts", ["created_at", "id"])


def downgrade() -> None:
    op.drop_table("forecasts")
    op.drop_table("model_versions")
