import asyncio
import time
from collections.abc import Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from app.ai.router import router as ai_router
from app.ai.graphs.router import router as graphs_router
from app.markets.router import router as market_router
from app.alerts.router import router as alerts_router
from app.alerts.scheduler import run_alert_notifications_forever
from app.analytics.router import router as analytics_router
from app.auth.bootstrap import bootstrap_superadmin
from app.auth.router import router as auth_router
from app.billing.router import router as billing_router
from app.broker.background import run_periodic_sync
from app.broker.router import router as broker_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.core.metrics import CONTENT_TYPE_LATEST, HTTP_REQUEST_DURATION_SECONDS, HTTP_REQUESTS_TOTAL, render_metrics
from app.db.session import SessionLocal, engine
from app.market_data.cache import redis_client
from app.intelligence.router import router as intelligence_router
from app.intelligence.router import ws_router as intelligence_ws_router
from app.intelligence.scheduler import run_daily_pipeline_forever
from app.backtesting.router import router as backtesting_router
from app.live_data.router import router as live_data_router
from app.market_data.router import router as market_data_router
from app.model_portfolio.router import router as model_portfolio_router
from app.onboarding.router import router as onboarding_router
from app.optimization.router import router as optimization_router
from app.orgs.router import router as orgs_router
from app.performance.router import router as performance_router
from app.performance.router import ws_router as performance_ws_router
from app.performance.scheduler import run_evaluation_pipeline_forever
from app.platform.router import router as platform_router
from app.portfolio.router import router as portfolio_router
from app.predictive.router import router as predictive_router
from app.reports.router import router as reports_router
from app.reports.router import ws_router as reports_ws_router
from app.reports.scheduler import run_weekly_report_scheduler_forever
from app.streaming.market_stream import market_stream
from app.hidden_gems.router import router as hidden_gems_router
from app.hidden_gems.scheduler import run_hidden_gems_forever
from app.predictive.forecast.scheduler import run_forecast_scoring_forever, run_forecast_training_forever
from app.stock_signals.router import router as stock_signals_router
from app.stock_signals.scheduler import run_stock_signals_forever
from app.markets.gating import market_disabled_reason
from app.streaming.router import router as streaming_router
from app.tax.router import router as tax_router
from app.watchlist.router import router as watchlist_router

configure_logging(settings.LOG_LEVEL)
logger = get_logger(__name__)

# Not logged as ordinary requests — polled frequently (health checks, a future
# metrics scraper) and would otherwise just be noise in every other request's
# real signal.
_UNLOGGED_PATHS = frozenset({"/health", "/metrics"})


@asynccontextmanager
async def lifespan(app: FastAPI):
    with SessionLocal() as db:
        bootstrap_superadmin(db)
    market_stream.start()
    tasks = [asyncio.create_task(job()) for _name, job in background_jobs()]
    yield
    market_stream.stop()
    for task in tasks:
        task.cancel()


def background_jobs() -> list[tuple[str, Callable]]:
    """The long-running jobs this deployment starts. A job whose market
    feature is off (e.g. research on India) is never started — its loop
    would only produce data the market can't show."""
    jobs = [
        # (market feature or None, name, job)
        ("broker_import", "broker_sync", lambda: run_periodic_sync(settings.BROKER_SYNC_INTERVAL_SECONDS)),
        (
            "research",
            "intelligence",
            lambda: run_daily_pipeline_forever(settings.INTELLIGENCE_PIPELINE_INTERVAL_SECONDS),
        ),
        (
            "research",
            "signal_evaluation",
            lambda: run_evaluation_pipeline_forever(settings.EVALUATION_PIPELINE_INTERVAL_SECONDS),
        ),
        (None, "weekly_report", run_weekly_report_scheduler_forever),
        (
            None,
            "alert_notifications",
            lambda: run_alert_notifications_forever(settings.ALERT_NOTIFICATION_INTERVAL_SECONDS),
        ),
        ("research", "stock_signals", run_stock_signals_forever),
        ("research", "hidden_gems", run_hidden_gems_forever),
        ("research", "forecast_training", run_forecast_training_forever),
        ("research", "forecast_scoring", run_forecast_scoring_forever),
    ]
    return [(name, job) for feature, name, job in jobs if feature is None or market_disabled_reason(feature, name) is None]


app = FastAPI(title=settings.APP_NAME, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)


@app.middleware("http")
async def log_and_measure_requests(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    duration_seconds = time.perf_counter() - start

    # The route *template* (e.g. "/portfolio/accounts/{account_id}"), not the
    # raw URL — using the raw path would give every distinct account/symbol
    # its own metric label, growing without bound as real data accumulates.
    # Only set once Starlette has resolved routing, which `call_next` above
    # guarantees; a 404 with no matching route falls back to the raw path.
    route = request.scope.get("route")
    path = route.path if route is not None else request.url.path

    HTTP_REQUESTS_TOTAL.labels(method=request.method, path=path, status_code=str(response.status_code)).inc()
    HTTP_REQUEST_DURATION_SECONDS.labels(method=request.method, path=path).observe(duration_seconds)

    if path not in _UNLOGGED_PATHS:
        logger.info(
            "%s %s %d",
            request.method,
            path,
            response.status_code,
            extra={
                "method": request.method,
                "path": path,
                "status_code": response.status_code,
                "duration_ms": round(duration_seconds * 1000, 2),
            },
        )
    return response

app.include_router(market_router)
app.include_router(auth_router)
app.include_router(billing_router)
app.include_router(orgs_router)
app.include_router(platform_router)
app.include_router(portfolio_router)
app.include_router(market_data_router)
app.include_router(analytics_router)
app.include_router(ai_router)
# LangGraph analysis (work in progress): mounted only when the deployment
# opts in; see app.ai.graphs.router for its auth and gating.
if settings.ENABLE_LANGGRAPH_GRAPHS:
    app.include_router(graphs_router)
app.include_router(alerts_router)
app.include_router(broker_router)
app.include_router(streaming_router)
app.include_router(predictive_router)
app.include_router(intelligence_router)
app.include_router(intelligence_ws_router)
app.include_router(performance_router)
app.include_router(performance_ws_router)
app.include_router(reports_router)
app.include_router(reports_ws_router)
app.include_router(optimization_router)
app.include_router(live_data_router)
app.include_router(backtesting_router)
app.include_router(model_portfolio_router)
app.include_router(onboarding_router)
app.include_router(tax_router)
app.include_router(stock_signals_router)
app.include_router(hidden_gems_router)
app.include_router(watchlist_router)


@app.get("/health", tags=["health"])
def health_check() -> dict:
    """Real connectivity checks, not just "the process is alive" — the
    previous version returned 200 even with Postgres/Redis both down. Always
    responds 200 itself (a monitor decides what "degraded" should mean, not
    this endpoint) but `database`/`redis` report the real, current state."""
    try:
        with engine.connect() as conn:
            conn.exec_driver_sql("SELECT 1")
        database_status = "ok"
    except Exception:
        database_status = "error"

    try:
        redis_client.ping()
        redis_status = "ok"
    except Exception:
        redis_status = "error"

    overall = "ok" if database_status == "ok" and redis_status == "ok" else "degraded"
    return {
        "status": overall,
        "app": settings.APP_NAME,
        "env": settings.ENV,
        "database": database_status,
        "redis": redis_status,
    }


@app.get("/metrics", include_in_schema=False)
def metrics_endpoint() -> Response:
    return Response(render_metrics(), media_type=CONTENT_TYPE_LATEST)
