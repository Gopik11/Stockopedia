from __future__ import annotations

from datetime import date as date_type
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ForecastModel(Base):
    """One trained model per (model_version, horizon): the model that shipped
    from that version's walk-forward (a baseline when the models didn't beat
    it). Global, not org-scoped, so every plan scores a symbol identically.
    `blob` is a joblib dump written only by app.predictive.forecast."""

    __tablename__ = "forecast_models"
    __table_args__ = (UniqueConstraint("model_version", "horizon", name="uq_forecast_model_version_horizon"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    model_version: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    horizon: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    blob: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    trained_through: Mapped[date_type | None] = mapped_column(Date, nullable=True)
    feature_set: Mapped[str] = mapped_column(String(40), nullable=False)
    training_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ForecastRun(Base):
    """Walk-forward metrics for one horizon of one training run: every model
    and both baselines, which one shipped, and why."""

    __tablename__ = "forecast_runs"
    __table_args__ = (UniqueConstraint("model_version", "horizon", name="uq_forecast_run_version_horizon"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    model_version: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    horizon: Mapped[int] = mapped_column(Integer, nullable=False)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    shipped: Mapped[str] = mapped_column(String(20), nullable=False)
    measured_edge: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    test_start: Mapped[str | None] = mapped_column(String(10), nullable=True)
    test_end: Mapped[str | None] = mapped_column(String(10), nullable=True)
    months: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    universe_size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    trained_through: Mapped[date_type | None] = mapped_column(Date, nullable=True)
    feature_set: Mapped[str] = mapped_column(String(40), nullable=False)
    splits: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ForecastScore(Base):
    """A stored research score for one symbol, horizon and as-of date. Null
    numbers mean "not scored" (short history, no close on the as-of date);
    `in_score` false means scored but not ranked (e.g. earnings inside the
    horizon). Never read by lots, tax, P&L or the optimizer."""

    __tablename__ = "forecast_scores"
    __table_args__ = (
        UniqueConstraint("as_of", "symbol", "horizon", name="uq_forecast_score_asof_symbol_horizon"),
        Index("ix_forecast_scores_asof_horizon", "as_of", "horizon"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    as_of: Mapped[date_type] = mapped_column(Date, nullable=False)
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)
    horizon: Mapped[int] = mapped_column(Integer, nullable=False)
    expected_excess: Mapped[float | None] = mapped_column(Float, nullable=True)
    p_up: Mapped[float | None] = mapped_column(Float, nullable=True)
    p_flat: Mapped[float | None] = mapped_column(Float, nullable=True)
    p_down: Mapped[float | None] = mapped_column(Float, nullable=True)
    interval_low: Mapped[float | None] = mapped_column(Float, nullable=True)
    interval_high: Mapped[float | None] = mapped_column(Float, nullable=True)
    model_version: Mapped[str] = mapped_column(String(40), nullable=False)
    model_kind: Mapped[str] = mapped_column(String(20), nullable=False)
    in_score: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    reason: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
