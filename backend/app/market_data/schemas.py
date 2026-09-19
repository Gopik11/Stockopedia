from datetime import datetime

from pydantic import BaseModel


class PriceResponse(BaseModel):
    symbol: str
    price: float
    currency: str
    as_of: datetime
    source: str


class FXRateResponse(BaseModel):
    base: str
    quote: str
    rate: float
    as_of: datetime
    source: str


class SectorResponse(BaseModel):
    symbol: str
    sector: str | None
    asset_class: str | None
    source: str
