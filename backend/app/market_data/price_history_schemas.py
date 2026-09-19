from datetime import date, datetime

from pydantic import BaseModel


class PriceHistoryPoint(BaseModel):
    price_date: date
    close_price: float


class PriceHistorySeries(BaseModel):
    symbol: str
    points: list[PriceHistoryPoint]


class PriceHistoryIngestRowError(BaseModel):
    row_number: int
    error: str


class PriceHistoryIngestResult(BaseModel):
    total_rows: int
    successful: int
    failed: int
    errors: list[PriceHistoryIngestRowError]
