"""Hidden Gems Lab API. Reading results requires the `labs` entitlement in the
backend itself (require_feature) and is open to viewers. Starting a scan and
reading the job status are superadmin-only: a scan makes thousands of Yahoo
calls over 2-3 hours and bills LLM calls to the whole deployment.

Results are always the latest *complete* scan; a running or failed scan never
replaces what users see."""

from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from starlette import status

from app.markets.gating import require_market_feature
from app.auth.dependencies import require_feature, require_superadmin
from app.core.config import settings
from app.core.exceptions import ConflictError
from app.db.models.hidden_gem import HiddenGem, HiddenGemScan
from app.db.models.instrument import Instrument
from app.db.models.user import User
from app.db.session import get_db
from app.markets.instrument_identity import resolve_instrument_identity
from app.entitlements import Entitlements
from app.hidden_gems import scheduler, fetch as research_fetch, research_agents
from app.hidden_gems.pipeline import UNIVERSE_LABEL
from app.hidden_gems.schemas import (
    FacetCount,
    HiddenGemRecord,
    HiddenGemsFacets,
    HiddenGemsResponse,
    ScanStatusResponse,
    SubScores,
)
from app.stock_signals.schemas import RunStartedResponse

router = APIRouter(prefix="/hidden-gems", tags=["hidden-gems"], dependencies=[Depends(require_market_feature("research"))])

DISCLAIMER = (
    "Analytical discovery signals only — not investment advice and not a recommendation to buy, sell, or hold. "
    "The Hidden Gem Score is a heuristic that has not been validated by a backtest; it does not estimate the "
    "probability of future growth."
)
SENTIMENT_SOURCE = (
    "Headline sentiment and event flags are scored by an LLM from Yahoo Finance headlines (finalists only); "
    "every other input is fetched market data."
)
METHODOLOGY = (
    "Score = 10 x (0.20 F + 0.20 G + 0.15 V + 0.15 M + 0.10 S + 0.10 N + 0.05 I + 0.05 R); each sub-score 0-10, "
    "ranked against the rest of the scan (valuation within the stock's sector). Universe: US-listed common stocks "
    "on NYSE, NASDAQ and NYSE American with market cap >= $300M, price >= $2 and >= $1M average daily dollar volume. "
    "Growth uses reported revenue growth, free-cash-flow growth and headline flags; no market-size (TAM) data is used. "
    "Sectors and industries are Yahoo Finance classifications, not GICS."
)

SCORE_COLUMNS = {
    "F": HiddenGem.score_f,
    "G": HiddenGem.score_g,
    "V": HiddenGem.score_v,
    "M": HiddenGem.score_m,
    "S": HiddenGem.score_s,
    "N": HiddenGem.score_n,
    "I": HiddenGem.score_i,
    "R": HiddenGem.score_r,
}
SortKey = Literal["score", "F", "G", "V", "M", "S", "N", "I", "R"]


def _latest_complete_scan(db: Session) -> HiddenGemScan | None:
    return db.scalar(
        select(HiddenGemScan)
        .where(HiddenGemScan.status == "complete")
        .order_by(HiddenGemScan.scan_date.desc())
        .limit(1)
    )


def _record(row: HiddenGem) -> HiddenGemRecord:
    return HiddenGemRecord(
        ticker=row.ticker,
        company_name=row.company_name,
        exchange=row.exchange,
        sector=row.sector,
        industry=row.industry,
        market_cap_category=row.market_cap_category,
        hidden_gem_score=row.hidden_gem_score,
        scores=SubScores(
            F=row.score_f, G=row.score_g, V=row.score_v, M=row.score_m,
            S=row.score_s, N=row.score_n, I=row.score_i, R=row.score_r,
        ),
        key_drivers=row.key_drivers,
        risk_notes=row.risk_notes,
        rank=row.rank,
        label=row.label,
        market_cap=row.market_cap,
        company_sentiment=row.company_sentiment,
        sentiment_delta=row.sentiment_delta,
        assumptions=row.assumptions,
    )


@router.get("/latest", response_model=HiddenGemsResponse)
def get_latest(
    sector: str | None = None,
    industry: str | None = None,
    cap: Literal["small", "mid", "large"] | None = None,
    min_score: float | None = Query(None, ge=0, le=100),
    min_F: float | None = Query(None, ge=0, le=10),
    min_G: float | None = Query(None, ge=0, le=10),
    min_V: float | None = Query(None, ge=0, le=10),
    min_M: float | None = Query(None, ge=0, le=10),
    min_S: float | None = Query(None, ge=0, le=10),
    min_N: float | None = Query(None, ge=0, le=10),
    min_I: float | None = Query(None, ge=0, le=10),
    min_R: float | None = Query(None, ge=0, le=10),
    improving_sentiment: bool = False,
    sort: SortKey = "score",
    limit: int = Query(200, ge=1, le=200),
    db: Session = Depends(get_db),
    _ent: Entitlements = Depends(require_feature("labs")),
) -> HiddenGemsResponse:
    scan = _latest_complete_scan(db)
    rows: list[HiddenGem] = []
    matched = 0
    if scan is not None:
        # Only finalists carry complete data (statements, insider activity,
        # scored headlines), so only they are offered as candidates.
        query = select(HiddenGem).where(HiddenGem.scan_id == scan.id, HiddenGem.is_finalist.is_(True))
        if sector:
            query = query.where(HiddenGem.sector == sector)
        if industry:
            query = query.where(HiddenGem.industry == industry)
        if cap:
            query = query.where(HiddenGem.market_cap_category == cap)
        if min_score is not None:
            query = query.where(HiddenGem.hidden_gem_score >= min_score)
        minimums = {"F": min_F, "G": min_G, "V": min_V, "M": min_M, "S": min_S, "N": min_N, "I": min_I, "R": min_R}
        for key, minimum in minimums.items():
            if minimum is not None:
                query = query.where(SCORE_COLUMNS[key] >= minimum)
        if improving_sentiment:
            query = query.where(HiddenGem.sentiment_delta > 0)
        matched = db.scalar(select(func.count()).select_from(query.subquery())) or 0
        order = HiddenGem.hidden_gem_score if sort == "score" else SCORE_COLUMNS[sort]
        rows = list(db.scalars(query.order_by(order.desc(), HiddenGem.rank).limit(min(limit, settings.HIDDEN_GEMS_TOP_N))))

    return HiddenGemsResponse(
        scan_timestamp=scan.finished_at if scan else None,
        scan_frequency=scan.frequency if scan else None,
        universe=UNIVERSE_LABEL,
        hidden_gems=[_record(row) for row in rows],
        scan_date=scan.scan_date if scan else None,
        engine_version=scan.engine_version if scan else None,
        universe_size=scan.universe_size if scan else 0,
        finalists=scan.finalists if scan else 0,
        matched=matched,
        methodology=METHODOLOGY,
        sentiment_source=SENTIMENT_SOURCE,
        disclaimer=DISCLAIMER,
        run_in_progress=scheduler.run_in_progress(),
    )


@router.get("/facets", response_model=HiddenGemsFacets)
def get_facets(
    db: Session = Depends(get_db), _ent: Entitlements = Depends(require_feature("labs"))
) -> HiddenGemsFacets:
    scan = _latest_complete_scan(db)
    if scan is None:
        return HiddenGemsFacets(scan_date=None, sectors=[], industries=[], market_cap_categories=[])

    def counts(column) -> list[FacetCount]:
        rows = db.execute(
            select(column, func.count())
            .where(HiddenGem.scan_id == scan.id, HiddenGem.is_finalist.is_(True))
            .group_by(column)
            .order_by(column)
        ).all()
        return [FacetCount(name=name, count=count) for name, count in rows]

    return HiddenGemsFacets(
        scan_date=scan.scan_date,
        sectors=counts(HiddenGem.sector),
        industries=counts(HiddenGem.industry),
        market_cap_categories=counts(HiddenGem.market_cap_category),
    )


@router.post("/run", response_model=RunStartedResponse, status_code=status.HTTP_202_ACCEPTED)
def start_run(background_tasks: BackgroundTasks, _admin: User = Depends(require_superadmin)) -> RunStartedResponse:
    if scheduler.run_in_progress():
        raise ConflictError("A Hidden Gems scan is already in progress")
    if scheduler.stock_signals_running():
        raise ConflictError("A Stock Signals run is in progress; start the scan after it finishes")
    # A sync callable in BackgroundTasks runs in Starlette's threadpool, off the
    # event loop — the scan takes over an hour and must never block other requests.
    background_tasks.add_task(scheduler.run_job, settings.HIDDEN_GEMS_UNIVERSE_LIMIT)
    return RunStartedResponse(
        started=True, message="Scan started; a full scan of ~3,500 US stocks takes roughly 2-3 hours."
    )


@router.get("/status", response_model=ScanStatusResponse)
def get_status(db: Session = Depends(get_db), _admin: User = Depends(require_superadmin)) -> ScanStatusResponse:
    last = db.scalar(select(HiddenGemScan).order_by(HiddenGemScan.scan_date.desc()).limit(1))
    return ScanStatusResponse(
        run_in_progress=scheduler.run_in_progress(),
        stock_signals_running=scheduler.stock_signals_running(),
        last_scan_date=last.scan_date if last else None,
        last_scan_status=last.status if last else None,
        universe_size=last.universe_size if last else 0,
        finalists=last.finalists if last else 0,
        started_at=last.started_at if last else None,
        finished_at=last.finished_at if last else None,
    )


@router.get("/research/{symbol}")
def run_agentic_stock_research(
    symbol: str,
    db: Session = Depends(get_db),
    _ent: Entitlements = Depends(require_feature("labs")),
) -> dict:
    """On-demand multi-agent evidence briefing for a single listed symbol."""
    from fastapi import HTTPException
    from app.live_data.fetch_news import get_news
    from app.hidden_gems import sentiment as headline_sentiment
    from app.predictive.forecast.earnings import next_earnings_date
    from datetime import date

    ticker = symbol.strip().upper()
    if not research_agents.is_valid_research_symbol(ticker):
        raise HTTPException(status_code=422, detail="Invalid symbol")

    provider_ticker = research_agents.provider_symbol(ticker)
    benchmark_ticker = research_agents.benchmark_symbol(ticker)
    info, prices, statements, headlines, benchmark = {}, {}, {}, [], {}
    limitations = []
    upcoming_earnings = None
    sentiment_result = None
    for label, operation in (
        ("fundamentals", lambda: research_fetch.fetch_info(provider_ticker, "on-demand")),
        ("technical", lambda: research_fetch.fetch_price_metrics(provider_ticker)),
        ("financial statements", lambda: research_fetch.fetch_statements(provider_ticker)),
        ("news", lambda: get_news(provider_ticker, limit=10)),
        ("benchmark", lambda: research_fetch.fetch_price_metrics(benchmark_ticker)),
    ):
        try:
            result = operation()
            if label == "fundamentals": info = result
            elif label == "technical": prices = result
            elif label == "financial statements": statements = result
            elif label == "news": headlines = result
            else: benchmark = result
        except Exception:
            limitations.append(f"{label} source unavailable")

    try:
        earnings_date = next_earnings_date(provider_ticker, date.today())
        upcoming_earnings = earnings_date.isoformat() if earnings_date else None
    except Exception:
        limitations.append("earnings calendar unavailable")

    if headlines:
        try:
            scored, sentiment_notes = headline_sentiment.score_headlines(
                {ticker: [item.get("title", "") for item in headlines if item.get("title")]},
                date.today(),
            )
            sentiment_result = scored.get(ticker)
            limitations.extend(sentiment_notes)
        except Exception:
            limitations.append("headline sentiment classification unavailable")

    sentiment_payload = (
        {"score": sentiment_result.score, "rationale": sentiment_result.rationale, "flags": sentiment_result.flags}
        if sentiment_result else None
    )
    agents = [
        research_agents.technical_agent(prices),
        research_agents.fundamental_agent(info, statements),
        research_agents.news_agent(headlines, sentiment_payload),
        research_agents.macro_agent(benchmark, benchmark_ticker),
        research_agents.risk_agent(info, prices, statements),
    ]
    company_name = info.get("company_name") or info.get("short_name") or ticker
    result = research_agents.synthesize(ticker, company_name, agents)
    result["limitations"] = sorted(set(result["limitations"] + limitations))
    from app.hidden_gems.evidence import build_source_manifest

    identity_filters = [Instrument.symbol == ticker]
    provider_isin = info.get("isin")
    if isinstance(provider_isin, str) and provider_isin.strip():
        identity_filters.append(Instrument.isin == provider_isin.strip().upper())
    identity_candidates = list(db.scalars(select(Instrument).where(or_(*identity_filters))))
    instrument_identity = resolve_instrument_identity(ticker, info, identity_candidates)
    instrument_identity["quote_type"] = info.get("quote_type")
    instrument_identity["provider"] = info.get("provider") or "Yahoo Finance via yfinance adapter"
    manifest = build_source_manifest(
        ticker=ticker,
        retrieved_at=result["as_of"],
        instrument=instrument_identity,
        sources=[
            {"source_id": "fundamentals", "source_type": "company_fundamentals", "provider": info.get("provider") or "Yahoo Finance via yfinance adapter", "availability": "returned" if info else "unavailable", "missing_reason": None if info else "provider returned no fundamental profile"},
            {"source_id": "price_history", "source_type": "market_price_history", "provider": "Yahoo Finance chart adapter", "availability": "returned" if prices else "unavailable", "observed_at": prices.get("observed_at"), "missing_reason": None if prices else "price history unavailable"},
            {"source_id": "financial_statements", "source_type": "financial_statements", "provider": "Yahoo Finance via yfinance adapter", "availability": "returned" if statements else "unavailable", "period_end_dates": statements.get("financial_period_ends", []), "missing_reason": None if statements else "financial statements unavailable; filing dates not exposed"},
            {"source_id": "benchmark", "source_type": "benchmark_price_history", "provider": "Yahoo Finance chart adapter", "availability": "returned" if benchmark else "unavailable", "instrument": benchmark_ticker, "observed_at": benchmark.get("observed_at"), "missing_reason": None if benchmark else "benchmark history unavailable"},
        ],
        news=agents[2]["evidence"]["headlines"],
    )
    source_ids = {
        "technical": ["price_history"],
        "fundamental": ["fundamentals", "financial_statements"],
        "news_sentiment": [item["source_id"] for item in manifest["news"]],
        "macro_regime": ["benchmark"],
        "risk": ["fundamentals", "price_history", "financial_statements"],
    }
    for agent in result["agents"]:
        agent["evidence_source_ids"] = source_ids.get(agent["agent"], [])
    result["sources"] = manifest
    result["earnings"] = {"next_report_date": upcoming_earnings, "availability": "returned" if upcoming_earnings else "unavailable", "provider": "Yahoo Finance earnings calendar via existing forecast adapter"}
    result["data_source"] = "PROVIDER_DATA"
    result["research_mode"] = "multi_agent_evidence_synthesis"
    return result
