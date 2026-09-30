"""One Hidden Gems scan: screen -> per-symbol data -> provisional score ->
finalist data + LLM headlines -> final score -> store every scored symbol.

Synchronous and slow by design (roughly 2-3 hours for ~3,500 symbols on the
rate-limited free Yahoo endpoints) — callers must run it off the event loop, never inline
in an async handler or at startup. A per-symbol fetch failure becomes a
recorded assumption for that symbol; only a failed universe screen aborts.
"""

import logging
import time
from datetime import date, datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import ExternalServiceError
from app.db.models.hidden_gem import HiddenGem, HiddenGemScan
from app.hidden_gems import fetch, sentiment
from app.hidden_gems.scoring import ENGINE_VERSION, GemInputs, GemScore, score_universe
from app.hidden_gems.universe import screen_universe
from app.live_data.fetch_market_data import RATE_LIMIT_SECONDS
from app.stock_signals.sentiment import MAX_HEADLINES

logger = logging.getLogger(__name__)

MACRO_SYMBOL = "SPY"
FREQUENCY = "weekly"
UNIVERSE_LABEL = "US equities (NYSE + NASDAQ + AMEX)"


class HiddenGemsPipeline:
    def __init__(self, db: Session, rate_limit_seconds: float = RATE_LIMIT_SECONDS) -> None:
        self.db = db
        self.rate_limit_seconds = rate_limit_seconds
        self._calls = 0

    def _pause(self) -> None:
        if self._calls and self.rate_limit_seconds:
            time.sleep(self.rate_limit_seconds)
        self._calls += 1

    def _stage2(self, candidate, scan_key: str) -> GemInputs:
        assumptions: list[str] = []
        self._pause()
        try:
            info = fetch.fetch_info(candidate.symbol, scan_key)
        except ExternalServiceError as exc:
            info = None
            assumptions.append(f"Fundamentals unavailable ({exc})")
        self._pause()
        try:
            prices = fetch.fetch_price_metrics(candidate.symbol)
        except ExternalServiceError as exc:
            prices = None
            assumptions.append(f"Price history unavailable ({exc})")

        sector = (info or {}).get("sector")
        industry = (info or {}).get("industry")
        if not sector:
            assumptions.append("Sector not reported; grouped as Unknown")
        return GemInputs(
            symbol=candidate.symbol,
            name=candidate.name,
            exchange=candidate.exchange,
            sector=sector or "Unknown",
            industry=industry or "Unknown",
            market_cap=(info or {}).get("market_cap") or candidate.market_cap,
            price=candidate.price,
            ma50=candidate.ma50,
            ma200=candidate.ma200,
            info=info,
            prices=prices,
            assumptions=assumptions,
        )

    def _stage3(self, item: GemInputs) -> list[str]:
        """Fills statements and insider data; returns the symbol's headlines."""
        item.is_finalist = True
        self._pause()
        try:
            item.statements = fetch.fetch_statements(item.symbol)
        except ExternalServiceError as exc:
            item.assumptions.append(f"Financial statements unavailable ({exc})")
        self._pause()
        try:
            item.insider = fetch.fetch_insider_activity(item.symbol)
        except ExternalServiceError as exc:
            item.assumptions.append(f"Insider transactions unavailable ({exc})")
        self._pause()
        try:
            return fetch.fetch_headlines(item.symbol, MAX_HEADLINES)
        except ExternalServiceError as exc:
            item.assumptions.append(f"Headlines unavailable ({exc})")
            return []

    def _previous_sentiment(self, scan_date: date) -> dict[str, float]:
        previous = self.db.scalar(
            select(HiddenGemScan)
            .where(HiddenGemScan.scan_date < scan_date, HiddenGemScan.status == "complete")
            .order_by(HiddenGemScan.scan_date.desc())
            .limit(1)
        )
        if previous is None:
            return {}
        rows = self.db.execute(
            select(HiddenGem.ticker, HiddenGem.company_sentiment).where(
                HiddenGem.scan_id == previous.id, HiddenGem.company_sentiment.is_not(None)
            )
        ).all()
        return {ticker: value for ticker, value in rows}

    def _start_scan(self, scan_date: date) -> HiddenGemScan:
        existing = self.db.scalar(select(HiddenGemScan).where(HiddenGemScan.scan_date == scan_date))
        if existing is not None:
            # Same-day re-run replaces that scan (explicit child delete: SQLite
            # doesn't enforce ON DELETE CASCADE without a pragma).
            self.db.execute(delete(HiddenGem).where(HiddenGem.scan_id == existing.id))
            self.db.delete(existing)
            self.db.flush()
        scan = HiddenGemScan(
            scan_date=scan_date,
            frequency=FREQUENCY,
            universe_size=0,
            finalists=0,
            started_at=datetime.now(timezone.utc),
            engine_version=ENGINE_VERSION,
            status="running",
        )
        self.db.add(scan)
        self.db.commit()
        return scan

    def run(self, scan_date: date | None = None, limit: int | None = None, finalists: int | None = None) -> int:
        scan_date = scan_date or datetime.now(timezone.utc).date()
        finalist_count = finalists if finalists is not None else settings.HIDDEN_GEMS_FINALISTS
        scan = self._start_scan(scan_date)
        try:
            count = self._run(scan, scan_date, limit, finalist_count)
        except Exception:
            self.db.rollback()
            scan.status = "failed"
            scan.finished_at = datetime.now(timezone.utc)
            self.db.commit()
            raise
        return count

    def _run(self, scan: HiddenGemScan, scan_date: date, limit: int | None, finalist_count: int) -> int:
        candidates = screen_universe(
            settings.HIDDEN_GEMS_MIN_MARKET_CAP,
            settings.HIDDEN_GEMS_MIN_PRICE,
            settings.HIDDEN_GEMS_MIN_DOLLAR_VOLUME,
            limit=limit or None,
        )
        logger.info("Hidden gems: scanning %d symbols", len(candidates))
        scan_key = scan_date.isoformat()
        inputs = [self._stage2(candidate, scan_key) for candidate in candidates]

        provisional = score_universe(inputs, macro_sentiment=None)
        finalist_symbols = {score.symbol for score in provisional[:finalist_count]}
        by_symbol = {item.symbol: item for item in inputs}

        headlines: dict[str, list[str]] = {}
        for symbol in sorted(finalist_symbols):
            headlines[symbol] = self._stage3(by_symbol[symbol])
        try:
            headlines[MACRO_SYMBOL] = fetch.fetch_headlines(MACRO_SYMBOL, MAX_HEADLINES)
        except ExternalServiceError:
            headlines[MACRO_SYMBOL] = []

        reads, notes = sentiment.score_headlines(headlines, scan_date)
        for note in notes:
            logger.warning("Hidden gems: %s", note)
        for symbol in finalist_symbols:
            item = by_symbol[symbol]
            read = reads.get(symbol)
            if read is not None:
                item.company_sentiment, item.sentiment_rationale, item.headline_flags = (
                    read.score,
                    read.rationale,
                    read.flags,
                )
            elif notes and headlines.get(symbol):
                item.assumptions.append("Headline sentiment could not be scored this scan (LLM unavailable or unparseable)")
        macro = reads.get(MACRO_SYMBOL)

        final = score_universe(inputs, macro_sentiment=macro.score if macro else None)
        ordered: list[GemScore] = [s for s in final if s.is_finalist] + [s for s in final if not s.is_finalist]
        previous = self._previous_sentiment(scan_date)

        for rank, score in enumerate(ordered, start=1):
            prior = previous.get(score.symbol)
            delta = (
                round(score.company_sentiment - prior, 4)
                if score.company_sentiment is not None and prior is not None
                else None
            )
            self.db.add(
                HiddenGem(
                    scan_id=scan.id,
                    rank=rank,
                    ticker=score.symbol,
                    company_name=score.name,
                    exchange=score.exchange,
                    sector=score.sector,
                    industry=score.industry,
                    market_cap=score.market_cap,
                    market_cap_category=score.market_cap_category,
                    hidden_gem_score=score.hidden_gem_score,
                    label=score.label,
                    score_f=score.scores["F"],
                    score_g=score.scores["G"],
                    score_v=score.scores["V"],
                    score_m=score.scores["M"],
                    score_s=score.scores["S"],
                    score_n=score.scores["N"],
                    score_i=score.scores["I"],
                    score_r=score.scores["R"],
                    company_sentiment=score.company_sentiment,
                    sentiment_delta=delta,
                    is_finalist=score.is_finalist,
                    key_drivers=score.key_drivers,
                    risk_notes=score.risk_notes,
                    assumptions=score.assumptions,
                    inputs=score.inputs,
                )
            )
        scan.universe_size = len(ordered)
        scan.finalists = len(finalist_symbols)
        scan.status = "complete"
        scan.finished_at = datetime.now(timezone.utc)
        self.db.commit()
        logger.info("Hidden gems: stored %d scored symbols (%d finalists) for %s", len(ordered), len(finalist_symbols), scan_date)
        return len(ordered)
