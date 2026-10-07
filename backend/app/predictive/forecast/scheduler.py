"""Prediction-layer jobs. Neither runs at startup (a run blocked the backend
for minutes after deploys before), both run off the event loop, and both wait
for Stock Signals and Hidden Gems to finish — all three lean on the same
rate-limited Yahoo endpoints and the same small VPS.

- Training: first Sunday of each month at FORECAST_TRAIN_HOUR_UTC, or the
  next Sunday slot when no model exists yet.
- Scoring: weekdays at FORECAST_SCORE_HOUR_UTC:FORECAST_SCORE_MINUTE_UTC,
  after Stock Signals has ingested the day's closes.
"""

import asyncio
import logging
from collections.abc import Callable
from datetime import datetime, timedelta, timezone

from app.core.config import settings
from app.core.metrics import BACKGROUND_JOB_RUNS_TOTAL
from app.db.session import SessionLocal
from app.hidden_gems import scheduler as hidden_gems_scheduler
from app.jobs.run_lock import DEFAULT_HEARTBEAT_SECONDS, RunLock, heartbeating
from app.predictive.forecast.pipeline import ForecastScorer, ForecastTrainer, latest_model_version
from app.stock_signals import pipeline as stock_signals_pipeline

logger = logging.getLogger(__name__)
RUN_LOCK = RunLock("forecast:run_lock")
BUSY_RETRY_SECONDS = 15 * 60
BUSY_MAX_RETRIES = 16
SUNDAY = 6


def run_in_progress() -> bool:
    return RUN_LOCK.in_progress()


def other_job_running() -> bool:
    return stock_signals_pipeline.run_in_progress() or hidden_gems_scheduler.run_in_progress()


def seconds_until_training(now: datetime, hour: int, have_model: bool) -> float:
    """Next first-Sunday-of-the-month slot strictly after `now`; with no model
    yet, the next Sunday slot of any week."""
    candidate = now.replace(hour=hour, minute=0, second=0, microsecond=0)
    candidate += timedelta(days=(SUNDAY - candidate.weekday()) % 7)
    if candidate <= now:
        candidate += timedelta(days=7)
    while have_model and candidate.day > 7:
        candidate += timedelta(days=7)
    return (candidate - now).total_seconds()


def seconds_until_scoring(now: datetime, hour: int, minute: int) -> float:
    """Next weekday (Mon-Fri) at hour:minute UTC strictly after `now`."""
    candidate = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if candidate <= now:
        candidate += timedelta(days=1)
    while candidate.weekday() >= 5:
        candidate += timedelta(days=1)
    return (candidate - now).total_seconds()


def _locked_run(job: str, work: Callable, heartbeat_seconds: float):
    if other_job_running():
        logger.info("Forecast %s: another market-data job is running; not starting", job)
        return None
    token = RUN_LOCK.acquire()
    if token is None:
        logger.info("Forecast %s: a forecast job is already running; skipping", job)
        return None
    db = SessionLocal()
    try:
        with heartbeating(RUN_LOCK.refresh, token, heartbeat_seconds, f"Forecast {job}"):
            result = work(db)
        BACKGROUND_JOB_RUNS_TOTAL.labels(job=f"forecast_{job}", outcome="success").inc()
        return result
    except Exception:
        BACKGROUND_JOB_RUNS_TOTAL.labels(job=f"forecast_{job}", outcome="failure").inc()
        logger.exception("Forecast %s failed", job)
        raise
    finally:
        db.close()
        RUN_LOCK.release(token)


def run_training(limit: int | None = None, heartbeat_seconds: float = DEFAULT_HEARTBEAT_SECONDS):
    return _locked_run("training", lambda db: ForecastTrainer(db).run(limit=limit), heartbeat_seconds)


def run_scoring(limit: int | None = None, heartbeat_seconds: float = DEFAULT_HEARTBEAT_SECONDS):
    return _locked_run("scoring", lambda db: ForecastScorer(db).run(limit=limit), heartbeat_seconds)


def _have_model() -> bool:
    db = SessionLocal()
    try:
        return latest_model_version(db) is not None
    finally:
        db.close()


async def _wait_for_quiet() -> None:
    for _attempt in range(BUSY_MAX_RETRIES):
        if not other_job_running():
            return
        await asyncio.sleep(BUSY_RETRY_SECONDS)


async def run_forecast_training_forever() -> None:
    while True:
        have_model = await asyncio.to_thread(_have_model)
        await asyncio.sleep(
            seconds_until_training(datetime.now(timezone.utc), settings.FORECAST_TRAIN_HOUR_UTC, have_model)
        )
        await _wait_for_quiet()
        try:
            await asyncio.to_thread(run_training)
        except Exception:
            pass  # logged and counted in _locked_run; keep the schedule alive


async def run_forecast_scoring_forever() -> None:
    while True:
        await asyncio.sleep(
            seconds_until_scoring(
                datetime.now(timezone.utc), settings.FORECAST_SCORE_HOUR_UTC, settings.FORECAST_SCORE_MINUTE_UTC
            )
        )
        await _wait_for_quiet()
        try:
            await asyncio.to_thread(run_scoring)
        except Exception:
            pass  # logged and counted in _locked_run; keep the schedule alive
