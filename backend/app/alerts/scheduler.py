import asyncio
import logging

from app.alerts.notifier import evaluate_and_notify_account
from app.db.session import SessionLocal
from app.portfolio import crud

logger = logging.getLogger(__name__)


async def run_alert_notifications_once() -> int:
    db = SessionLocal()
    try:
        accounts = crud.list_all_accounts(db)
        total_new = 0
        for account in accounts:
            total_new += len(evaluate_and_notify_account(db, account))
        return total_new
    finally:
        db.close()


async def run_alert_notifications_forever(interval_seconds: float = 86400.0) -> None:
    while True:
        try:
            sent = await run_alert_notifications_once()
            if sent:
                logger.info("Alert notification run sent %d new alert(s)", sent)
        except Exception:
            logger.exception("Alert notification run failed")
        await asyncio.sleep(interval_seconds)
