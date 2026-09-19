import asyncio
import logging

from app.db.models.signal import Signal
from app.db.session import SessionLocal
from app.intelligence.pipeline import DailyIntelligencePipeline
from app.streaming.connection_manager import connection_manager

logger = logging.getLogger(__name__)


async def run_pipeline_once() -> list[Signal]:
    db = SessionLocal()
    try:
        pipeline = DailyIntelligencePipeline(db)
        results = pipeline.run()
        await connection_manager.broadcast(
            "intelligence",
            {
                "type": "daily_signals_ready",
                "date": str(results[0].date) if results else None,
                "signal_count": len(results),
            },
        )
        return results
    finally:
        db.close()


async def run_daily_pipeline_forever(interval_seconds: float = 86400.0) -> None:
    while True:
        try:
            await run_pipeline_once()
        except Exception:
            logger.exception("Daily intelligence pipeline run failed")
        await asyncio.sleep(interval_seconds)
