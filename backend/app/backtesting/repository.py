from datetime import date as date_type
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.backtest_result import BacktestResult


class BacktestRepository:
    """Persists and retrieves `BacktestResult` rows — global, shared data (like
    `PriceHistory`), not scoped to a user or account."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def upsert(self, *, symbol: str, model_type: str, result: dict[str, Any]) -> BacktestResult:
        existing = self.db.scalar(
            select(BacktestResult).where(
                BacktestResult.symbol == symbol, BacktestResult.model_type == model_type
            )
        )
        date_range = result.get("date_range") or {}
        fields = {
            "sample_size": result["sample_size"],
            "date_range_start": date_type.fromisoformat(date_range["start"]) if date_range.get("start") else None,
            "date_range_end": date_type.fromisoformat(date_range["end"]) if date_range.get("end") else None,
            "hit_rate": result["hit_rate"],
            "precision": result["precision"],
            "recall": result["recall"],
            "baseline_always_up_hit_rate": result["baseline_always_up_hit_rate"],
            "baseline_random_hit_rate": result["baseline_random_hit_rate"],
            "beats_always_up_baseline": result["beats_always_up_baseline"],
            "beats_random_baseline": result["beats_random_baseline"],
            "mean_daily_strategy_return": result["mean_daily_strategy_return"],
            "mean_daily_buy_and_hold_return": result["mean_daily_buy_and_hold_return"],
            "mean_daily_strategy_return_net_of_costs": result.get("mean_daily_strategy_return_net_of_costs"),
            "num_trades": result.get("num_trades"),
            "fee_bps": result.get("fee_bps", 0.0),
            "slippage_bps": result.get("slippage_bps", 0.0),
            "reason": result.get("reason"),
        }

        if existing is not None:
            for key, value in fields.items():
                setattr(existing, key, value)
            self.db.commit()
            self.db.refresh(existing)
            return existing

        record = BacktestResult(symbol=symbol, model_type=model_type, **fields)
        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        return record

    def get_all(self) -> list[BacktestResult]:
        return list(self.db.scalars(select(BacktestResult).order_by(BacktestResult.symbol)))

    def get_for_symbol(self, symbol: str) -> list[BacktestResult]:
        return list(
            self.db.scalars(
                select(BacktestResult).where(BacktestResult.symbol == symbol).order_by(BacktestResult.model_type)
            )
        )
