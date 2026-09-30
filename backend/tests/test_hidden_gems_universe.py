import pytest

from app.core.exceptions import ExternalServiceError
from app.hidden_gems import universe


def _quote(symbol: str, market_cap: float, **overrides) -> dict:
    quote = {
        "symbol": symbol,
        "longName": f"{symbol} Corporation",
        "quoteType": "EQUITY",
        "exchange": "NMS",
        "marketCap": market_cap,
        "regularMarketPrice": 20.0,
        "averageDailyVolume3Month": 200_000,
        "fiftyDayAverage": 19.0,
        "twoHundredDayAverage": 18.0,
        "fiftyTwoWeekChangePercent": 12.5,
    }
    quote.update(overrides)
    return quote


def _fake_screen(pages: list[list[dict]], total: int, calls: list):
    def screen(query, offset=0, size=250, sortField=None, sortAsc=None):
        calls.append(offset)
        index = offset // size
        return {"total": total, "quotes": pages[index] if index < len(pages) else []}

    return screen


def test_pages_through_the_screener_until_total(monkeypatch):
    first = [_quote(f"A{i:03d}", 400e6 + i) for i in range(250)]
    second = [_quote(f"B{i:03d}", 900e6 + i) for i in range(10)]
    calls: list[int] = []
    monkeypatch.setattr(universe.yf, "screen", _fake_screen([first, second], total=260, calls=calls))

    candidates = universe.screen_universe(300e6, 2.0, 1e6)

    assert calls == [0, 250]
    assert len(candidates) == 260
    assert candidates == sorted(candidates, key=lambda c: c.symbol)
    assert candidates[0].exchange == "NASDAQ"


def test_floor_and_security_type_filters(monkeypatch):
    quotes = [
        _quote("GOOD", 500e6),
        _quote("PENNY", 500e6, regularMarketPrice=1.5),
        _quote("THIN", 500e6, averageDailyVolume3Month=10_000),  # $200k/day
        _quote("WARR", 500e6, longName="Acme Holdings Warrants"),
        _quote("UNIT", 500e6, longName="Blank Check Acquisition Corp Units"),
        _quote("PREF", 500e6, longName="Big Bank 5.25% Preferred Series A"),
        _quote("ETF", 500e6, quoteType="ETF"),
        _quote("OTC", 500e6, exchange="PNK"),
        _quote("ADR", 500e6, longName="Global Pharma American Depositary Shares", exchange="NYQ"),
    ]
    monkeypatch.setattr(universe.yf, "screen", _fake_screen([quotes], total=len(quotes), calls=[]))

    symbols = {c.symbol for c in universe.screen_universe(300e6, 2.0, 1e6)}

    assert symbols == {"GOOD", "ADR"}


def test_limit_samples_evenly_across_market_caps(monkeypatch):
    quotes = [_quote(f"S{i:03d}", 300e6 + i * 1e8) for i in range(100)]
    monkeypatch.setattr(universe.yf, "screen", _fake_screen([quotes], total=100, calls=[]))

    sample = universe.screen_universe(300e6, 2.0, 1e6, limit=10)

    assert len(sample) == 10
    caps = sorted(c.market_cap for c in sample)
    assert caps[0] < 1e9 and caps[-1] > 9e9


def test_screener_failure_aborts_instead_of_scanning_a_partial_universe(monkeypatch):
    def broken(*args, **kwargs):
        raise RuntimeError("429 Too Many Requests")

    monkeypatch.setattr(universe.yf, "screen", broken)
    with pytest.raises(ExternalServiceError, match="screener failed"):
        universe.screen_universe(300e6, 2.0, 1e6)


def test_empty_screener_result_is_an_error(monkeypatch):
    monkeypatch.setattr(universe.yf, "screen", _fake_screen([[]], total=0, calls=[]))
    with pytest.raises(ExternalServiceError, match="no quotes"):
        universe.screen_universe(300e6, 2.0, 1e6)
