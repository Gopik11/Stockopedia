import uuid
from datetime import date

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user, require_write_access
from app.db.session import get_db
from app.live_data.fetch_fundamentals import get_fundamentals
from app.live_data.fetch_news import get_news
from app.market_data import price_history_service, service
from app.market_data.price_history_schemas import PriceHistoryIngestResult, PriceHistorySeries
from app.market_data.schemas import FundamentalsResponse, FXRateResponse, NewsResponse, PriceResponse, SectorResponse

router = APIRouter(prefix="/market_data", tags=["market_data"], dependencies=[Depends(get_current_user)])


@router.get("/price/{symbol}", response_model=PriceResponse)
def get_price(symbol: str) -> PriceResponse:
    return service.get_price(symbol)


@router.get("/fundamentals/{symbol}", response_model=FundamentalsResponse)
def get_fundamentals_endpoint(symbol: str) -> FundamentalsResponse:
    return FundamentalsResponse(**get_fundamentals(symbol))


@router.get("/news/{symbol}", response_model=NewsResponse)
def get_news_endpoint(symbol: str) -> NewsResponse:
    return NewsResponse(symbol=symbol.upper().strip(), items=get_news(symbol))


@router.get("/fx", response_model=FXRateResponse)
def get_fx_rate(base: str, quote: str) -> FXRateResponse:
    return service.get_fx_rate(base, quote)


@router.get("/sector/{symbol}", response_model=SectorResponse)
def get_sector(symbol: str, db: Session = Depends(get_db)) -> SectorResponse:
    return service.get_sector(symbol, db)


@router.post("/price_history/ingest", response_model=PriceHistoryIngestResult)
async def ingest_price_history(
    file: UploadFile = File(...), db: Session = Depends(get_db), _org_id: uuid.UUID = Depends(require_write_access)
) -> PriceHistoryIngestResult:
    file_bytes = await file.read()
    return price_history_service.ingest_price_history_csv(db, file_bytes)


@router.get("/price_history/{symbol}", response_model=PriceHistorySeries)
def get_price_history(
    symbol: str,
    start: date | None = None,
    end: date | None = None,
    db: Session = Depends(get_db),
) -> PriceHistorySeries:
    return price_history_service.get_price_series(db, symbol, start, end)
