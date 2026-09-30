import asyncio
import logging
import threading
from datetime import datetime, timedelta, timezone

from app.core.config import settings
from app.core.metrics import BACKGROUND_JOB_RUNS_TOTAL
from app.db.session import SessionLocal
from app.stock_signals.pipeline import (
    RUN_LOCK_HEARTBEAT_SECONDS,
    StockSignalPipeline,
    acquire_run_lock,
    refresh_run_lock,
    release_run_lock,
)

logger = logging.getLogger(__name__)
JOB_NAME = "stock_signals"


def seconds_until_next_run(now: datetime, run_hour_utc: int) -> float:
    """Next weekday (Mon-Fri) at run_hour_utc:00 UTC strictly after `now`."""
    candidate = now.replace(hour=run_hour_utc, minute=0, second=0, microsecond=0)
    if candidate <= now:
        candidate += timedelta(days=1)
    while candidate.weekday() >= 5:
        candidate += timedelta(days=1)
    return (candidate - now).total_seconds()


def _heartbeat(token: str, stop: threading.Event, interval: float) -> None:
    """Keeps the run lock alive while this process is working. If the process
    dies, the heartbeat dies with it and the lock expires on its own."""
    while not stop.wait(interval):
        try:
            if not refresh_run_lock(token):
                logger.warning("Stock signals: run lock was lost mid-run (expired or taken over)")
                return
        except Exception:
            logger.exception("Stock signals: run lock heartbeat failed; retrying")


def run_job(limit: int | None = None, heartbeat_seconds: float = RUN_LOCK_HEARTBEAT_SECONDS) -> int | None:
    """One full run in its own DB session, guarded by the heartbeated Redis
    run lock. Returns the number of symbols scored, or None if another run
    holds the lock. Synchronous — call via asyncio.to_thread."""
    token = acquire_run_lock()
    if token is None:
        logger.info("Stock signals: a run is already in progress; skipping")
        return None
    stop = threading.Event()
    heartbeat = threading.Thread(
        target=_heartbeat, args=(token, stop, heartbeat_seconds), name="stock-signals-lock-heartbeat", daemon=True
    )
    heartbeat.start()
    db = SessionLocal()
    try:
        count = StockSignalPipeline(db).run(limit=limit or None)
        BACKGROUND_JOB_RUNS_TOTAL.labels(job=JOB_NAME, outcome="success").inc()
        return count
    except Exception:
        BACKGROUND_JOB_RUNS_TOTAL.labels(job=JOB_NAME, outcome="failure").inc()
        logger.exception("Stock signals run failed")
        raise
    finally:
        stop.set()
        heartbeat.join()
        db.close()
        release_run_lock(token)


async def run_stock_signals_forever() -> None:
    """Never runs at startup: a full run takes 15-25 minutes, and doing it on
    boot (as the older pipelines do) is exactly what kept the backend
    unresponsive for minutes after every deploy. Waits for the next scheduled
    slot, then runs the synchronous pipeline in a worker thread."""
    while True:
        await asyncio.sleep(seconds_until_next_run(datetime.now(timezone.utc), settings.STOCK_SIGNALS_RUN_HOUR_UTC))
        try:
            await asyncio.to_thread(run_job, settings.STOCK_SIGNALS_UNIVERSE_LIMIT)
        except Exception:
            pass  # already logged and counted in run_job; keep the schedule alive
