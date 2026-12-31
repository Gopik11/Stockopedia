from app.markets.instrument_identity import resolve_instrument_identity


def _instrument(id, symbol, exchange, currency, isin=None):
    return {"id": id, "symbol": symbol, "exchange": exchange, "currency": currency, "isin": isin}


def test_unique_isin_resolves_even_when_provider_and_platform_symbols_differ():
    rows = [_instrument(7, "NSE:RELIANCE", "NSE", "INR", "INE002A01018")]
    result = resolve_instrument_identity(
        "NSE:RELIANCE",
        {"provider_symbol": "RELIANCE.NS", "exchange": "National Stock Exchange", "currency": "INR", "isin": "INE002A01018"},
        rows,
    )
    assert result["canonical_instrument_id"] == 7
    assert result["identity_status"] == "resolved"
    assert result["identity_match_method"] == "isin"


def test_duplicate_isin_is_disambiguated_by_explicit_exchange():
    rows = [
        _instrument(7, "NSE:RELIANCE", "NSE", "INR", "INE002A01018"),
        _instrument(8, "BSE:RELIANCE", "BSE", "INR", "INE002A01018"),
    ]
    result = resolve_instrument_identity(
        "NSE:RELIANCE", {"isin": "INE002A01018", "currency": "INR"}, rows
    )
    assert result["canonical_instrument_id"] == 7
    assert result["identity_status"] == "resolved"
    assert result["identity_match_method"] == "isin"


def test_exact_listing_requires_symbol_exchange_and_currency():
    rows = [_instrument(9, "NSE:RELIANCE", "NSE", "INR")]
    result = resolve_instrument_identity(
        "NSE:RELIANCE",
        {"provider_symbol": "RELIANCE.NS", "exchange": "National Stock Exchange", "currency": "INR"},
        rows,
    )
    assert result["canonical_instrument_id"] == 9
    assert result["identity_match_method"] == "exact_listing"


def test_ticker_only_or_missing_provider_metadata_stays_unresolved():
    rows = [_instrument(10, "AAPL", "NASDAQ", "USD")]
    result = resolve_instrument_identity("AAPL", {"provider_symbol": "AAPL"}, rows)
    assert result["canonical_instrument_id"] is None
    assert result["identity_status"] == "unresolved"


def test_same_ticker_on_two_exchanges_does_not_cross_map():
    rows = [
        _instrument(11, "NSE:TCS", "NSE", "INR"),
        _instrument(12, "BSE:TCS", "BSE", "INR"),
    ]
    result = resolve_instrument_identity(
        "BSE:TCS", {"provider_symbol": "TCS.BO", "exchange": "BSE", "currency": "INR"}, rows
    )
    assert result["canonical_instrument_id"] == 12


def test_conflicting_isin_metadata_does_not_resolve():
    rows = [_instrument(13, "NSE:RELIANCE", "NSE", "INR", "INE002A01018")]
    result = resolve_instrument_identity(
        "BSE:RELIANCE",
        {"isin": "INE002A01018", "exchange": "BSE", "currency": "INR"},
        rows,
    )
    assert result["canonical_instrument_id"] is None
    assert result["identity_status"] == "conflicting_metadata"


def test_invalid_isin_and_missing_exchange_or_currency_do_not_create_match():
    rows = [_instrument(14, "AAPL", "NASDAQ", "USD", "NOT-AN-ISIN")]
    result = resolve_instrument_identity(
        "AAPL", {"isin": "NOT-AN-ISIN", "exchange": "NASDAQ"}, rows
    )
    assert result["canonical_instrument_id"] is None
    assert result["identity_status"] == "unresolved"
