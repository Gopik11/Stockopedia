import asyncio
import logging

from app.core.metrics import BACKGROUND_JOB_RUNS_TOTAL
from app.db.models.signal import Signal
from app.db.session import SessionLocal
from app.intelligence.pipeline import DailyIntelligencePipeline
from app.streaming.connection_manager import connection_manager

logger = logging.getLogger(__name__)
JOB_NAME = "intelligence"


def _run_pipeline_sync() -> tuple[list[Signal], str | None]:
    db = SessionLocal()
    try:
        results = DailyIntelligencePipeline(db).run()
        return results, (str(results[0].date) if results else None)
    finally:
        db.close()


async def run_pipeline_once() -> list[Signal]:
    # Runs in a worker thread: the pipeline fits models for every held symbol,
    # and run inline on the event loop at startup it kept the whole API from
    # answering (2026-11-02: unhealthy for 40+ minutes after a restart).
    results, run_date = await asyncio.to_thread(_run_pipeline_sync)
    await connection_manager.broadcast(
        "intelligence",
        {"type": "daily_signals_ready", "date": run_date, "signal_count": len(results)},
    )
    return results


async def run_daily_pipeline_forever(interval_seconds: float = 86400.0) -> None:
    while True:
        try:
            await run_pipeline_once()
            BACKGROUND_JOB_RUNS_TOTAL.labels(job=JOB_NAME, outcome="success").inc()
        except Exception:
            BACKGROUND_JOB_RUNS_TOTAL.labels(job=JOB_NAME, outcome="failure").inc()
            logger.exception("Daily intelligence pipeline run failed")
        await asyncio.sleep(interval_seconds)
