import asyncio
import logging

from app.core.metrics import BACKGROUND_JOB_RUNS_TOTAL
from app.db.models.signal_performance import SignalPerformance
from app.db.session import SessionLocal
from app.performance.evaluation_pipeline import EvaluationPipeline
from app.streaming.connection_manager import connection_manager

logger = logging.getLogger(__name__)
JOB_NAME = "performance"


def _run_evaluation_sync() -> tuple[list[SignalPerformance], str | None]:
    db = SessionLocal()
    try:
        results = EvaluationPipeline(db).run()
        return results, (str(results[0].date) if results else None)
    finally:
        db.close()


async def run_evaluation_pipeline_once() -> list[SignalPerformance]:
    # Worker thread, never the event loop (see app.intelligence.scheduler).
    results, run_date = await asyncio.to_thread(_run_evaluation_sync)
    await connection_manager.broadcast(
        "performance",
        {"type": "signal_performance_ready", "date": run_date, "evaluated_count": len(results)},
    )
    return results


async def run_evaluation_pipeline_forever(interval_seconds: float = 86400.0) -> None:
    while True:
        try:
            await run_evaluation_pipeline_once()
            BACKGROUND_JOB_RUNS_TOTAL.labels(job=JOB_NAME, outcome="success").inc()
        except Exception:
            BACKGROUND_JOB_RUNS_TOTAL.labels(job=JOB_NAME, outcome="failure").inc()
            logger.exception("Signal evaluation pipeline run failed")
        await asyncio.sleep(interval_seconds)
