import uuid
from datetime import date as date_type
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.signal_metrics import SignalMetrics
from app.db.models.signal_performance import SignalPerformance


class PerformanceRepository:
    """Persists and retrieves `SignalPerformance` (per-signal realized outcomes) and
    `SignalMetrics` (rolling accuracy/alpha metrics) rows — the Phase 5 counterpart
    of `intelligence.repository.SignalRepository`."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def upsert_performance(
        self,
        *,
        signal_id: uuid.UUID,
        user_id: uuid.UUID,
        org_id: uuid.UUID,
        portfolio_id: int,
        asset: str,
        date: date_type,
        **fields: Any,
    ) -> SignalPerformance:
        existing = self.db.scalar(select(SignalPerformance).where(SignalPerformance.signal_id == signal_id))
        if existing is not None:
            for key, value in fields.items():
                setattr(existing, key, value)
            existing.user_id = user_id
            existing.org_id = org_id
            existing.portfolio_id = portfolio_id
            existing.asset = asset
            existing.date = date
            self.db.commit()
            self.db.refresh(existing)
            return existing

        record = SignalPerformance(
            signal_id=signal_id, user_id=user_id, org_id=org_id, portfolio_id=portfolio_id, asset=asset, date=date, **fields
        )
        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        return record

    def get_today(self, portfolio_id: int, user_id: uuid.UUID) -> list[SignalPerformance]:
        latest_date = self.db.scalar(
            select(SignalPerformance.date)
            .where(SignalPerformance.portfolio_id == portfolio_id, SignalPerformance.user_id == user_id)
            .order_by(SignalPerformance.date.desc())
            .limit(1)
        )
        if latest_date is None:
            return []
        return list(
            self.db.scalars(
                select(SignalPerformance)
                .where(
                    SignalPerformance.portfolio_id == portfolio_id,
                    SignalPerformance.user_id == user_id,
                    SignalPerformance.date == latest_date,
                )
                .order_by(SignalPerformance.asset)
            )
        )

    def get_history(
        self, portfolio_id: int, user_id: uuid.UUID, asset: str | None = None, limit: int = 90
    ) -> list[SignalPerformance]:
        stmt = select(SignalPerformance).where(
            SignalPerformance.portfolio_id == portfolio_id, SignalPerformance.user_id == user_id
        )
        if asset is not None:
            stmt = stmt.where(SignalPerformance.asset == asset)
        stmt = stmt.order_by(SignalPerformance.date.desc()).limit(limit)
        return list(self.db.scalars(stmt))

    def get_latest_metrics(
        self, portfolio_id: int, user_id: uuid.UUID, asset: str | None = None
    ) -> list[SignalMetrics]:
        stmt = select(SignalMetrics).where(
            SignalMetrics.portfolio_id == portfolio_id, SignalMetrics.user_id == user_id
        )
        if asset is not None:
            stmt = stmt.where(SignalMetrics.asset == asset)
        stmt = stmt.order_by(SignalMetrics.asset, SignalMetrics.date.desc())
        return list(self.db.scalars(stmt))
