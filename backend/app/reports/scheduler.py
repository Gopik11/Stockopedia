import asyncio
import logging
from datetime import date as date_type
from datetime import datetime, timedelta, timezone

from app.core.metrics import BACKGROUND_JOB_RUNS_TOTAL
from app.db.session import SessionLocal
from app.portfolio import crud
from app.reports.pdf_builder import generate_weekly_report_pdf
from app.reports.report_builder import WeeklyReportBuilder
from app.reports.repository import WeeklyReportRepository
from app.streaming.connection_manager import connection_manager

logger = logging.getLogger(__name__)
JOB_NAME = "reports"

TARGET_WEEKDAY = 6  # Python's date.weekday(): Monday=0 ... Sunday=6
TARGET_HOUR_UTC = 23


def seconds_until_next_run(reference: datetime | None = None) -> float:
    """Seconds from `reference` (defaults to now, UTC) until the next Sunday 23:00
    UTC — always strictly in the future, so a call made at exactly that instant
    schedules the *following* week's run rather than firing twice in a row."""
    reference = reference or datetime.now(timezone.utc)
    days_ahead = (TARGET_WEEKDAY - reference.weekday()) % 7
    candidate = (reference + timedelta(days=days_ahead)).replace(
        hour=TARGET_HOUR_UTC, minute=0, second=0, microsecond=0
    )
    if candidate <= reference:
        candidate += timedelta(days=7)
    return (candidate - reference).total_seconds()


async def run_weekly_reports_once() -> int:
    db = SessionLocal()
    try:
        builder = WeeklyReportBuilder(db)
        repository = WeeklyReportRepository(db)
        accounts = crud.list_all_accounts(db)

        generated = 0
        for account in accounts:
            report = builder.build(account)
            pdf_bytes = generate_weekly_report_pdf(report)
            repository.upsert(
                user_id=account.user_id,
                org_id=account.org_id,
                portfolio_id=account.id,
                week_start=date_type.fromisoformat(report["week_start"]),
                week_end=date_type.fromisoformat(report["week_end"]),
                report_json=report,
                pdf_blob=pdf_bytes,
            )
            generated += 1

        await connection_manager.broadcast("reports", {"type": "weekly_report_ready", "generated_count": generated})
        return generated
    finally:
        db.close()


async def run_weekly_report_scheduler_forever() -> None:
    while True:
        try:
            delay = seconds_until_next_run()
            logger.info("Weekly report scheduler sleeping %.0f seconds until next Sunday 23:00 UTC", delay)
            await asyncio.sleep(delay)
            await run_weekly_reports_once()
            BACKGROUND_JOB_RUNS_TOTAL.labels(job=JOB_NAME, outcome="success").inc()
        except Exception:
            BACKGROUND_JOB_RUNS_TOTAL.labels(job=JOB_NAME, outcome="failure").inc()
            logger.exception("Weekly report scheduler run failed")
            await asyncio.sleep(60)  # avoid a tight crash loop if something's badly wrong
