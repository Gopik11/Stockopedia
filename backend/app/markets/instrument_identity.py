"""Conservative mapping from provider listings to canonical platform instruments.

A symbol is never treated as globally unique. Resolution requires a unique,
verified ISIN match or a unique exact listing match with exchange and currency.
"""
from __future__ import annotations

import re
from typing import Any, Iterable

_ISIN = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")
_INDIA_EXCHANGES = {"NSE", "BSE"}


def _text(value: Any) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    return value.strip().upper()


def _valid_isin(value: Any) -> str | None:
    normalized = _text(value)
    return normalized if normalized and _ISIN.fullmatch(normalized) else None


def _field(candidate: Any, name: str) -> Any:
    if isinstance(candidate, dict):
        return candidate.get(name)
    return getattr(candidate, name, None)


def resolve_instrument_identity(
    requested_symbol: str,
    provider_metadata: dict[str, Any],
    candidates: Iterable[Any],
) -> dict[str, Any]:
    """Return an auditable identity result; ambiguous or weak matches stay unresolved."""
    requested = _text(requested_symbol) or ""
    prefix, separator, code = requested.partition(":")
    explicit_exchange = prefix if separator and prefix in _INDIA_EXCHANGES and code else None
    listing_code = code if explicit_exchange else requested
    provider_symbol = _text(provider_metadata.get("provider_symbol")) or requested
    provider_exchange = _text(provider_metadata.get("exchange"))
    provider_currency = _text(provider_metadata.get("currency"))
    provider_isin = _valid_isin(provider_metadata.get("isin"))
    rows = list(candidates)

    def result(status: str, instrument_id: int | None = None, method: str | None = None):
        return {
            "canonical_instrument_id": instrument_id,
            "identity_status": status,
            "identity_match_method": method,
            "requested_symbol": requested,
            "provider_symbol": provider_symbol,
            "market": "IN" if explicit_exchange else "unknown",
            "exchange": explicit_exchange or provider_exchange,
            "currency": provider_currency,
            "provider_isin": provider_isin,
        }

    if provider_isin:
        isin_matches = [row for row in rows if _valid_isin(_field(row, "isin")) == provider_isin]
        if len(isin_matches) > 1 and explicit_exchange:
            isin_matches = [
                row for row in isin_matches
                if _text(_field(row, "exchange")) == explicit_exchange
                and (not provider_currency or _text(_field(row, "currency")) == provider_currency)
            ]
        if len(isin_matches) > 1:
            return result("ambiguous", method="isin")
        if len(isin_matches) == 1:
            match = isin_matches[0]
            candidate_exchange = _text(_field(match, "exchange"))
            candidate_currency = _text(_field(match, "currency"))
            if provider_currency and candidate_currency != provider_currency:
                return result("conflicting_metadata", method="isin")
            if explicit_exchange and candidate_exchange != explicit_exchange:
                return result("conflicting_metadata", method="isin")
            return result("resolved", int(_field(match, "id")), "isin")

    # Exact listing identity is deliberately strict. Provider exchange and
    # currency must both be present; ticker-only and guessed exchange matches
    # are not sufficient for a canonical mapping.
    if not provider_exchange or not provider_currency:
        return result("unresolved", method=None)
    expected_exchange = explicit_exchange or provider_exchange
    matches = [
        row for row in rows
        if _text(_field(row, "symbol")) == requested
        and _text(_field(row, "exchange")) == expected_exchange
        and _text(_field(row, "currency")) == provider_currency
    ]
    if len(matches) > 1:
        return result("ambiguous", method="exact_listing")
    if len(matches) == 1:
        return result("resolved", int(_field(matches[0], "id")), "exact_listing")
    return result("unresolved", method=None)
