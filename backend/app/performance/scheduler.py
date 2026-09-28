import asyncio
import logging

from app.core.metrics import BACKGROUND_JOB_RUNS_TOTAL
from app.db.models.signal_performance import SignalPerformance
from app.db.session import SessionLocal
from app.performance.evaluation_pipeline import EvaluationPipeline
from app.streaming.connection_manager import connection_manager

logger = logging.getLogger(__name__)
JOB_NAME = "performance"


async def run_evaluation_pipeline_once() -> list[SignalPerformance]:
    db = SessionLocal()
    try:
        pipeline = EvaluationPipeline(db)
        results = pipeline.run()
        await connection_manager.broadcast(
            "performance",
            {
                "type": "signal_performance_ready",
                "date": str(results[0].date) if results else None,
                "evaluated_count": len(results),
            },
        )
        return results
    finally:
        db.close()


async def run_evaluation_pipeline_forever(interval_seconds: float = 86400.0) -> None:
    while True:
        try:
            await run_evaluation_pipeline_once()
            BACKGROUND_JOB_RUNS_TOTAL.labels(job=JOB_NAME, outcome="success").inc()
        except Exception:
            BACKGROUND_JOB_RUNS_TOTAL.labels(job=JOB_NAME, outcome="failure").inc()
            logger.exception("Signal evaluation pipeline run failed")
        await asyncio.sleep(interval_seconds)
