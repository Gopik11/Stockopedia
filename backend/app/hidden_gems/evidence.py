"""Evidence provenance helpers for agentic research responses."""
from __future__ import annotations

from datetime import datetime, timezone
from urllib.parse import urlparse


def _parse_timestamp(value):
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except (TypeError, ValueError, OverflowError):
        return None


def _safe_url(value):
    if not isinstance(value, str):
        return None
    try:
        parsed = urlparse(value.strip())
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return None
        if parsed.username is not None or parsed.password is not None:
            return None
        _ = parsed.port
    except (TypeError, ValueError):
        return None
    return value.strip()


def freshness_status(published_at, retrieved_at):
    published = _parse_timestamp(published_at)
    retrieved = _parse_timestamp(retrieved_at)
    if published is None or retrieved is None:
        return "unknown"
    age_seconds = (retrieved - published).total_seconds()
    if age_seconds < 0:
        return "unknown"
    if age_seconds <= 7 * 86400:
        return "fresh"
    if age_seconds <= 30 * 86400:
        return "aging"
    return "stale"


def build_source_manifest(ticker, retrieved_at, sources, news, instrument=None):
    """Build provenance without inventing provider observation or filing dates."""
    identity = instrument or {
        "requested_symbol": ticker,
        "provider_symbol": ticker,
        "canonical_instrument_id": None,
        "identity_status": "provider_listing_symbol_only",
        "market": "unknown",
        "exchange": None,
        "currency": None,
        "quote_type": None,
    }
    items = []
    for source in sources:
        observed_at = source.get("observed_at")
        items.append({
            "source_id": source["source_id"],
            "instrument": source.get("instrument", ticker),
            "source_type": source["source_type"],
            "provider": source["provider"],
            "availability": source["availability"],
            "observed_at": observed_at,
            "retrieved_at": retrieved_at,
            "freshness": freshness_status(observed_at, retrieved_at),
            "period_end_dates": source.get("period_end_dates", []),
            "publication_date": source.get("publication_date"),
            "url": _safe_url(source.get("url")),
            "missing_reason": source.get("missing_reason"),
        })
    news_items = []
    for index, item in enumerate(news[:10]):
        published_at = item.get("published_at")
        news_items.append({
            "source_id": f"news_{index + 1}",
            "source_type": "news_headline",
            "provider": item.get("publisher") or "news provider (publisher not supplied)",
            "availability": "returned",
            "title": item.get("title"),
            "observed_at": published_at,
            "retrieved_at": retrieved_at,
            "freshness": freshness_status(published_at, retrieved_at),
            "url": _safe_url(item.get("url")),
            "missing_reason": "publication timestamp not supplied" if not published_at else None,
        })
    return {
        "manifest_version": 2,
        "data_source": "PROVIDER_DATA",
        "instrument_identity": identity,
        "instrument": ticker,
        "retrieved_at": retrieved_at,
        "items": items,
        "news": news_items,
        "freshness_policy": {"fresh": "within 7 days", "aging": "8–30 days", "stale": "over 30 days", "unknown": "timestamp unavailable or anomalous"},
        "limitations": [
            "Provider observation timestamps are not exposed for every dataset.",
            "Financial period-end dates are not filing or publication dates.",
            "A canonical platform instrument ID is not yet available from the current adapter.",
        ],
    }
