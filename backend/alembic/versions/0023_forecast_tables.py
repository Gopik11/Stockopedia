"""add forecast_models, forecast_runs and forecast_scores tables

Revision ID: 0023
Revises: 0022
Create Date: 2026-10-07

Point-in-time walk-forward research scores for the /predict stack — see
app.predictive.forecast and app.db.models.forecast. Global (not org-scoped)
and never read by lots, tax or P&L. Additive only.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0023"
down_revision: Union[str, None] = "0022"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "forecast_models",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("model_version", sa.String(length=40), nullable=False),
        sa.Column("horizon", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("blob", sa.LargeBinary(), nullable=False),
        sa.Column("trained_through", sa.Date(), nullable=True),
        sa.Column("feature_set", sa.String(length=40), nullable=False),
        sa.Column("training_rows", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("model_version", "horizon", name="uq_forecast_model_version_horizon"),
    )
    op.create_index("ix_forecast_models_model_version", "forecast_models", ["model_version"])
    op.create_table(
        "forecast_runs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("model_version", sa.String(length=40), nullable=False),
        sa.Column("horizon", sa.Integer(), nullable=False),
        sa.Column("metrics", sa.JSON(), nullable=False),
        sa.Column("shipped", sa.String(length=20), nullable=False),
        sa.Column("measured_edge", sa.Boolean(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("test_start", sa.String(length=10), nullable=True),
        sa.Column("test_end", sa.String(length=10), nullable=True),
        sa.Column("months", sa.Integer(), nullable=False),
        sa.Column("universe_size", sa.Integer(), nullable=False),
        sa.Column("trained_through", sa.Date(), nullable=True),
        sa.Column("feature_set", sa.String(length=40), nullable=False),
        sa.Column("splits", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("model_version", "horizon", name="uq_forecast_run_version_horizon"),
    )
    op.create_index("ix_forecast_runs_model_version", "forecast_runs", ["model_version"])
    op.create_table(
        "forecast_scores",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("as_of", sa.Date(), nullable=False),
        sa.Column("symbol", sa.String(length=20), nullable=False),
        sa.Column("horizon", sa.Integer(), nullable=False),
        sa.Column("expected_excess", sa.Float(), nullable=True),
        sa.Column("p_up", sa.Float(), nullable=True),
        sa.Column("p_flat", sa.Float(), nullable=True),
        sa.Column("p_down", sa.Float(), nullable=True),
        sa.Column("interval_low", sa.Float(), nullable=True),
        sa.Column("interval_high", sa.Float(), nullable=True),
        sa.Column("model_version", sa.String(length=40), nullable=False),
        sa.Column("model_kind", sa.String(length=20), nullable=False),
        sa.Column("in_score", sa.Boolean(), nullable=False),
        sa.Column("reason", sa.String(length=200), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("as_of", "symbol", "horizon", name="uq_forecast_score_asof_symbol_horizon"),
    )
    op.create_index("ix_forecast_scores_asof_horizon", "forecast_scores", ["as_of", "horizon"])


def downgrade() -> None:
    op.drop_index("ix_forecast_scores_asof_horizon", table_name="forecast_scores")
    op.drop_table("forecast_scores")
    op.drop_index("ix_forecast_runs_model_version", table_name="forecast_runs")
    op.drop_table("forecast_runs")
    op.drop_index("ix_forecast_models_model_version", table_name="forecast_models")
    op.drop_table("forecast_models")
