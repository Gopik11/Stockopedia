import uuid
from datetime import date as date_type
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.optimization_result import OptimizationResult
from app.optimization.schemas import OptimizationResultRead


class OptimizationRepository:
    """Persists and retrieves `OptimizationResult` rows — the Phase 7 counterpart
    of `reports.repository.WeeklyReportRepository` / `performance.repository.PerformanceRepository`."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def upsert(
        self,
        *,
        user_id: uuid.UUID,
        org_id: uuid.UUID,
        portfolio_id: int,
        date: date_type,
        optimal_weights: dict[str, float],
        rationale: dict[str, Any],
        risk_metrics: dict[str, Any],
    ) -> OptimizationResult:
        existing = self.db.scalar(
            select(OptimizationResult).where(
                OptimizationResult.org_id == org_id,
                OptimizationResult.portfolio_id == portfolio_id,
                OptimizationResult.date == date,
            )
        )
        if existing is not None:
            existing.user_id = user_id
            existing.optimal_weights = optimal_weights
            existing.rationale = rationale
            existing.risk_metrics = risk_metrics
            self.db.commit()
            self.db.refresh(existing)
            return existing

        record = OptimizationResult(
            user_id=user_id, org_id=org_id, portfolio_id=portfolio_id, date=date,
            optimal_weights=optimal_weights, rationale=rationale, risk_metrics=risk_metrics,
        )
        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        return record

    def get_latest(self, portfolio_id: int, org_id: uuid.UUID) -> OptimizationResult | None:
        return self.db.scalar(
            select(OptimizationResult)
            .where(OptimizationResult.portfolio_id == portfolio_id, OptimizationResult.org_id == org_id)
            .order_by(OptimizationResult.date.desc())
            .limit(1)
        )

    def get_history(self, portfolio_id: int, org_id: uuid.UUID, limit: int = 90) -> list[OptimizationResult]:
        return list(
            self.db.scalars(
                select(OptimizationResult)
                .where(OptimizationResult.portfolio_id == portfolio_id, OptimizationResult.org_id == org_id)
                .order_by(OptimizationResult.date.desc())
                .limit(limit)
            )
        )


def to_read(record: OptimizationResult) -> OptimizationResultRead:
    rationale = record.rationale
    return OptimizationResultRead(
        id=record.id,
        portfolio_id=record.portfolio_id,
        date=record.date,
        method=rationale.get("method", "mean_variance"),
        optimal_weights=record.optimal_weights,
        current_weights=rationale.get("current_weights", {}),
        factor_exposures=rationale.get("factor_exposures", {}),
        alpha_scores=rationale.get("alpha_scores", {}),
        regime_context=rationale.get("regime_context"),
        regime_adjustment=rationale.get("regime_adjustment"),
        factor_adjustment=rationale.get("factor_adjustment"),
        constraints_applied=rationale.get("constraints_applied", {}),
        notes=rationale.get("notes", []),
        symbols_used=rationale.get("symbols_used", []),
        symbols_excluded=rationale.get("symbols_excluded", []),
        risk_metrics=record.risk_metrics,
        rebalance=rationale.get(
            "rebalance",
            {"trades": [], "turnover": 0.0, "estimated_cost": 0.0, "cost_bps_assumption": 5.0, "portfolio_value": 0.0},
        ),
        created_at=record.created_at,
    )
