import asyncio
import logging

from app.alerts.notifier import evaluate_and_notify_account
from app.core.metrics import BACKGROUND_JOB_RUNS_TOTAL
from app.db.session import SessionLocal
from app.portfolio import crud

logger = logging.getLogger(__name__)
JOB_NAME = "alerts"


def _run_alert_notifications_sync() -> int:
    db = SessionLocal()
    try:
        accounts = crud.list_all_accounts(db)
        total_new = 0
        for account in accounts:
            total_new += len(evaluate_and_notify_account(db, account))
        return total_new
    finally:
        db.close()


async def run_alert_notifications_once() -> int:
    # Worker thread, never the event loop (see app.intelligence.scheduler).
    return await asyncio.to_thread(_run_alert_notifications_sync)


async def run_alert_notifications_forever(interval_seconds: float = 86400.0) -> None:
    while True:
        try:
            sent = await run_alert_notifications_once()
            BACKGROUND_JOB_RUNS_TOTAL.labels(job=JOB_NAME, outcome="success").inc()
            if sent:
                logger.info("Alert notification run sent %d new alert(s)", sent)
        except Exception:
            BACKGROUND_JOB_RUNS_TOTAL.labels(job=JOB_NAME, outcome="failure").inc()
            logger.exception("Alert notification run failed")
        await asyncio.sleep(interval_seconds)
