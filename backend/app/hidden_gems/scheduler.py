import asyncio
import logging
from datetime import datetime, timedelta, timezone

from app.core.config import settings
from app.core.metrics import BACKGROUND_JOB_RUNS_TOTAL
from app.db.session import SessionLocal
from app.hidden_gems.pipeline import HiddenGemsPipeline
from app.jobs.run_lock import DEFAULT_HEARTBEAT_SECONDS, RunLock, heartbeating
from app.stock_signals import pipeline as stock_signals_pipeline

logger = logging.getLogger(__name__)
JOB_NAME = "hidden_gems"
RUN_LOCK = RunLock("hidden_gems:run_lock")
# Both jobs lean on the same rate-limited Yahoo endpoints; a scheduled scan
# that finds a Stock Signals run in progress waits and tries again.
BUSY_RETRY_SECONDS = 30 * 60
BUSY_MAX_RETRIES = 12


def run_in_progress() -> bool:
    return RUN_LOCK.in_progress()


def stock_signals_running() -> bool:
    return stock_signals_pipeline.run_in_progress()


def seconds_until_next_run(now: datetime, weekday: int, run_hour_utc: int) -> float:
    """Next `weekday` (0=Mon..6=Sun) at run_hour_utc:00 UTC strictly after `now`."""
    candidate = now.replace(hour=run_hour_utc, minute=0, second=0, microsecond=0)
    candidate += timedelta(days=(weekday - candidate.weekday()) % 7)
    if candidate <= now:
        candidate += timedelta(days=7)
    return (candidate - now).total_seconds()


def run_job(
    limit: int | None = None,
    finalists: int | None = None,
    heartbeat_seconds: float = DEFAULT_HEARTBEAT_SECONDS,
) -> int | None:
    """One full scan in its own DB session, guarded by the heartbeated Redis
    run lock. Returns the number of symbols stored, or None if a scan is
    already running or Stock Signals is. Synchronous — call via asyncio.to_thread."""
    if stock_signals_running():
        logger.info("Hidden gems: a Stock Signals run is in progress; not starting")
        return None
    token = RUN_LOCK.acquire()
    if token is None:
        logger.info("Hidden gems: a scan is already in progress; skipping")
        return None
    db = SessionLocal()
    try:
        with heartbeating(RUN_LOCK.refresh, token, heartbeat_seconds, "Hidden gems"):
            count = HiddenGemsPipeline(db).run(limit=limit or None, finalists=finalists)
        BACKGROUND_JOB_RUNS_TOTAL.labels(job=JOB_NAME, outcome="success").inc()
        return count
    except Exception:
        BACKGROUND_JOB_RUNS_TOTAL.labels(job=JOB_NAME, outcome="failure").inc()
        logger.exception("Hidden gems scan failed")
        raise
    finally:
        db.close()
        RUN_LOCK.release(token)


async def run_hidden_gems_forever() -> None:
    """Never runs at startup: a scan takes 2-3 hours of Yahoo calls, and
    running on boot is what kept the backend unresponsive after deploys.
    Waits for the next weekly slot, then runs the scan in a worker thread."""
    while True:
        await asyncio.sleep(
            seconds_until_next_run(
                datetime.now(timezone.utc), settings.HIDDEN_GEMS_RUN_WEEKDAY, settings.HIDDEN_GEMS_RUN_HOUR_UTC
            )
        )
        for _attempt in range(BUSY_MAX_RETRIES):
            if not stock_signals_running():
                break
            await asyncio.sleep(BUSY_RETRY_SECONDS)
        try:
            await asyncio.to_thread(run_job, settings.HIDDEN_GEMS_UNIVERSE_LIMIT)
        except Exception:
            pass  # already logged and counted in run_job; keep the schedule alive
