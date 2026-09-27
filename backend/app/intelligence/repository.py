import uuid
from datetime import date as date_type
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.signal import Signal


class SignalRepository:
    """Persists and retrieves daily predictive-intelligence `Signal` rows."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def upsert(
        self,
        *,
        portfolio_id: int,
        org_id: uuid.UUID,
        asset: str,
        date: date_type,
        user_id: uuid.UUID,
        **fields: Any,
    ) -> Signal:
        existing = self.db.scalar(
            select(Signal).where(Signal.portfolio_id == portfolio_id, Signal.asset == asset, Signal.date == date)
        )
        if existing is not None:
            for key, value in fields.items():
                setattr(existing, key, value)
            existing.user_id = user_id
            existing.org_id = org_id
            self.db.commit()
            self.db.refresh(existing)
            return existing

        signal = Signal(portfolio_id=portfolio_id, org_id=org_id, asset=asset, date=date, user_id=user_id, **fields)
        self.db.add(signal)
        self.db.commit()
        self.db.refresh(signal)
        return signal

    def get_for_date(self, portfolio_id: int, date: date_type, org_id: uuid.UUID) -> list[Signal]:
        return list(
            self.db.scalars(
                select(Signal)
                .where(Signal.portfolio_id == portfolio_id, Signal.date == date, Signal.org_id == org_id)
                .order_by(Signal.asset)
            )
        )

    def get_latest(self, portfolio_id: int, org_id: uuid.UUID) -> list[Signal]:
        latest_date = self.db.scalar(
            select(Signal.date)
            .where(Signal.portfolio_id == portfolio_id, Signal.org_id == org_id)
            .order_by(Signal.date.desc())
            .limit(1)
        )
        if latest_date is None:
            return []
        return self.get_for_date(portfolio_id, latest_date, org_id)

    def get_history(
        self, portfolio_id: int, org_id: uuid.UUID, asset: str | None = None, limit: int = 90
    ) -> list[Signal]:
        stmt = select(Signal).where(Signal.portfolio_id == portfolio_id, Signal.org_id == org_id)
        if asset is not None:
            stmt = stmt.where(Signal.asset == asset)
        stmt = stmt.order_by(Signal.date.desc()).limit(limit)
        return list(self.db.scalars(stmt))
