import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.ai.router import router as ai_router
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
from app.core.logging import configure_logging
from app.db.session import SessionLocal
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
from app.streaming.router import router as streaming_router

configure_logging(settings.LOG_LEVEL)


@asynccontextmanager
async def lifespan(app: FastAPI):
    with SessionLocal() as db:
        bootstrap_superadmin(db)
    market_stream.start()
    sync_task = asyncio.create_task(run_periodic_sync(settings.BROKER_SYNC_INTERVAL_SECONDS))
    intelligence_task = asyncio.create_task(
        run_daily_pipeline_forever(settings.INTELLIGENCE_PIPELINE_INTERVAL_SECONDS)
    )
    evaluation_task = asyncio.create_task(
        run_evaluation_pipeline_forever(settings.EVALUATION_PIPELINE_INTERVAL_SECONDS)
    )
    weekly_report_task = asyncio.create_task(run_weekly_report_scheduler_forever())
    alert_notification_task = asyncio.create_task(
        run_alert_notifications_forever(settings.ALERT_NOTIFICATION_INTERVAL_SECONDS)
    )
    yield
    market_stream.stop()
    sync_task.cancel()
    intelligence_task.cancel()
    evaluation_task.cancel()
    weekly_report_task.cancel()
    alert_notification_task.cancel()
    weekly_report_task.cancel()


app = FastAPI(title=settings.APP_NAME, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)

app.include_router(auth_router)
app.include_router(billing_router)
app.include_router(orgs_router)
app.include_router(platform_router)
app.include_router(portfolio_router)
app.include_router(market_data_router)
app.include_router(analytics_router)
app.include_router(ai_router)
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


@app.get("/health", tags=["health"])
def health_check() -> dict:
    return {"status": "ok", "app": settings.APP_NAME, "env": settings.ENV}
