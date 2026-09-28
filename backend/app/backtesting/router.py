"""In-process API for the frontend's real-backtest panel — same reuse pattern
as `live_data.router`: calls `walk_forward.backtest_ml_direction_signal`
directly against its own `db` session rather than looping back over HTTP.
`GET /backtesting/results` requires no positions/portfolio_id — backtest
results are global, shared data (see `BacktestResult`'s own docstring)."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, require_write_access
from app.backtesting.repository import BacktestRepository
from app.backtesting.schemas import BacktestResultRead, BacktestResultsResponse, RunBacktestRequest
from app.backtesting.walk_forward import backtest_ml_direction_signal
from app.db.session import get_db

router = APIRouter(prefix="/backtesting", tags=["backtesting"], dependencies=[Depends(get_current_user)])


@router.get("/results", response_model=BacktestResultsResponse)
def get_results(db: Session = Depends(get_db)) -> BacktestResultsResponse:
    repository = BacktestRepository(db)
    return BacktestResultsResponse(results=[BacktestResultRead.model_validate(r) for r in repository.get_all()])


@router.post("/run", response_model=BacktestResultsResponse)
def run_backtest(
    payload: RunBacktestRequest, db: Session = Depends(get_db), _org_id: uuid.UUID = Depends(require_write_access)
) -> BacktestResultsResponse:
    repository = BacktestRepository(db)
    for symbol in payload.symbols:
        result = backtest_ml_direction_signal(
            db, symbol, model_type=payload.model_type, fee_bps=payload.fee_bps, slippage_bps=payload.slippage_bps
        )
        repository.upsert(symbol=symbol, model_type=payload.model_type, result=result)

    return BacktestResultsResponse(results=[BacktestResultRead.model_validate(r) for r in repository.get_all()])
