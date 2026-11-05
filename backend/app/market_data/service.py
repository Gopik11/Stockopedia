from datetime import datetime, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import ExternalServiceError
from app.db.models.instrument import Instrument
from app.market_data.cache import cache_get, cache_set
from app.markets.registry import get_market
from app.market_data.schemas import FXRateResponse, PriceResponse, SectorResponse


def get_price(symbol: str) -> PriceResponse:
    symbol = symbol.upper().strip()
    cache_key = f"price:{symbol}"

    cached = cache_get(cache_key)
    if cached is not None:
        return PriceResponse(**cached)

    try:
        response = httpx.get(
            f"{settings.MARKET_DATA_API_URL}/price/{symbol}",
            params={"apikey": settings.MARKET_DATA_API_KEY},
            timeout=10.0,
        )
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise ExternalServiceError(f"Failed to fetch price for {symbol}: {exc}") from exc

    result = PriceResponse(
        symbol=symbol,
        price=float(payload["price"]),
        currency=payload.get("currency", get_market().currency),
        as_of=datetime.now(timezone.utc),
        source="market_data_api",
    )
    cache_set(cache_key, result.model_dump(mode="json"))
    return result


def get_fx_rate(base: str, quote: str) -> FXRateResponse:
    base, quote = base.upper().strip(), quote.upper().strip()
    cache_key = f"fx:{base}:{quote}"

    cached = cache_get(cache_key)
    if cached is not None:
        return FXRateResponse(**cached)

    try:
        response = httpx.get(
            settings.FX_API_URL,
            params={"base": base, "quote": quote, "apikey": settings.MARKET_DATA_API_KEY},
            timeout=10.0,
        )
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise ExternalServiceError(f"Failed to fetch FX rate {base}/{quote}: {exc}") from exc

    result = FXRateResponse(
        base=base,
        quote=quote,
        rate=float(payload["rate"]),
        as_of=datetime.now(timezone.utc),
        source="fx_api",
    )
    cache_set(cache_key, result.model_dump(mode="json"))
    return result


def get_sector(symbol: str, db: Session) -> SectorResponse:
    symbol = symbol.upper().strip()

    instrument = db.scalar(select(Instrument).where(Instrument.symbol == symbol))
    if instrument is not None and instrument.sector is not None:
        return SectorResponse(
            symbol=symbol, sector=instrument.sector, asset_class=instrument.asset_class, source="database"
        )

    cache_key = f"sector:{symbol}"
    cached = cache_get(cache_key)
    if cached is not None:
        return SectorResponse(**cached)

    try:
        response = httpx.get(
            f"{settings.MARKET_DATA_API_URL}/sector/{symbol}",
            params={"apikey": settings.MARKET_DATA_API_KEY},
            timeout=10.0,
        )
        response.raise_for_status()
        payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise ExternalServiceError(f"Failed to fetch sector metadata for {symbol}: {exc}") from exc

    result = SectorResponse(
        symbol=symbol,
        sector=payload.get("sector"),
        asset_class=payload.get("asset_class"),
        source="market_data_api",
    )
    cache_set(cache_key, result.model_dump(mode="json"))
    return result
