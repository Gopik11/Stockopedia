import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_org_id, require_write_access
from app.db.session import get_db
from app.optimization.optimizer import OptimizerCore
from app.optimization.repository import OptimizationRepository, to_read
from app.optimization.schemas import (
    HistoryOptimizationResponse,
    LatestOptimizationResponse,
    OptimizationResultRead,
    OptimizationRunRequest,
)
from app.portfolio.service import require_account

router = APIRouter(prefix="/optimization", tags=["optimization"])


@router.post("/run", response_model=OptimizationResultRead)
def run_optimization(
    payload: OptimizationRunRequest, db: Session = Depends(get_db), org_id: uuid.UUID = Depends(require_write_access)
) -> OptimizationResultRead:
    account = require_account(db, payload.portfolio_id, org_id)

    optimizer = OptimizerCore(db)
    result = optimizer.run(account, payload.method, payload.constraints)

    repository = OptimizationRepository(db)
    record = repository.upsert(
        user_id=account.user_id,
        org_id=org_id,
        portfolio_id=account.id,
        date=datetime.now(timezone.utc).date(),
        optimal_weights=result["optimal_weights"],
        rationale=result["rationale"],
        risk_metrics=result["risk_metrics"],
    )

    return to_read(record)


@router.get("/latest", response_model=LatestOptimizationResponse)
def get_latest(
    portfolio_id: int, db: Session = Depends(get_db), org_id: uuid.UUID = Depends(get_current_org_id)
) -> LatestOptimizationResponse:
    require_account(db, portfolio_id, org_id)
    repository = OptimizationRepository(db)
    record = repository.get_latest(portfolio_id, org_id)
    return LatestOptimizationResponse(result=to_read(record) if record else None)


@router.get("/history", response_model=HistoryOptimizationResponse)
def get_history(
    portfolio_id: int,
    limit: int = 90,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
) -> HistoryOptimizationResponse:
    require_account(db, portfolio_id, org_id)
    repository = OptimizationRepository(db)
    records = repository.get_history(portfolio_id, org_id, limit)
    return HistoryOptimizationResponse(results=[to_read(record) for record in records])
