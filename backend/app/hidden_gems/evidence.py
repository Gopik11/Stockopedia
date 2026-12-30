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
        # Reject malformed hosts and credential-bearing links. Evidence links
        # are opened in a browser, so they must not smuggle userinfo or invalid
        # authority syntax into the client.
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            return None
        if parsed.username is not None or parsed.password is not None:
            return None
        _ = parsed.port  # Access validates malformed/out-of-range port values.
    except (TypeError, ValueError):
        return None
    return value.strip()


def freshness_status(published_at, retrieved_at):
    published = _parse_timestamp(published_at)
    retrieved = _parse_timestamp(retrieved_at)
    if published is None or retrieved is None:
        return "unknown"
    age_seconds = (retrieved - published).total_seconds()
    # Future publication timestamps are data-quality anomalies, not fresh news.
    if age_seconds < 0:
        return "unknown"
    if age_seconds <= 7 * 86400:
        return "fresh"
    if age_seconds <= 30 * 86400:
        return "aging"
    return "stale"


def build_source_manifest(ticker, retrieved_at, sources, news):
    """Build an auditable manifest; never infer missing source timestamps."""
    items = [{
        "source_id": source["source_id"],
        "instrument": source.get("instrument", ticker),
        "source_type": source["source_type"],
        "provider": source["provider"],
        "availability": source["availability"],
        "observed_at": None,
        "retrieved_at": retrieved_at,
        "freshness": "unknown",
        "freshness_note": "Provider observation timestamp is not exposed by the current adapter.",
        "url": None,
    } for source in sources]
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
        })
    return {
        "manifest_version": 1,
        "instrument": ticker,
        "retrieved_at": retrieved_at,
        "items": items,
        "news": news_items,
        "freshness_policy": {"fresh": "within 7 days", "aging": "8–30 days", "stale": "over 30 days", "unknown": "timestamp unavailable"},
    }