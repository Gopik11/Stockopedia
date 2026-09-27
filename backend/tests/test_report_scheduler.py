from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.db.models.weekly_report import WeeklyReport
from app.reports import scheduler
from tests.conftest import TestingSessionLocal


def _find_utc_datetime(target_weekday: int, hour: int) -> datetime:
    day = datetime(2026, 3, 1, hour, 0, 0, tzinfo=timezone.utc)
    while day.weekday() != target_weekday:
        day += timedelta(days=1)
    return day


def test_seconds_until_next_run_from_monday_morning():
    monday_morning = _find_utc_datetime(target_weekday=0, hour=9)

    delay = scheduler.seconds_until_next_run(monday_morning)

    next_run = monday_morning + timedelta(seconds=delay)
    assert next_run.weekday() == 6  # Sunday
    assert next_run.hour == 23
    assert next_run > monday_morning


def test_seconds_until_next_run_just_after_sunday_23_00_schedules_next_week():
    just_after = _find_utc_datetime(target_weekday=6, hour=23) + timedelta(minutes=1)

    delay = scheduler.seconds_until_next_run(just_after)

    next_run = just_after + timedelta(seconds=delay)
    assert next_run.weekday() == 6
    assert (next_run - just_after).days >= 6  # rolls to the following Sunday, not the same one


def test_seconds_until_next_run_exactly_at_target_rolls_to_next_week():
    exactly_at_target = _find_utc_datetime(target_weekday=6, hour=23)

    delay = scheduler.seconds_until_next_run(exactly_at_target)

    assert delay == pytest.approx(7 * 24 * 3600)


@pytest.mark.asyncio
async def test_run_weekly_reports_once_generates_one_report_per_account(client, second_client, monkeypatch):
    # `run_weekly_reports_once` opens its own `SessionLocal()` (the production
    # session factory, bound to `settings.DATABASE_URL`) rather than taking a
    # session via dependency injection, since it also runs from a background
    # asyncio task with no request to inject one — so it must be pointed at the
    # test's in-memory SQLite session factory here, or it silently talks to
    # whatever real database `DATABASE_URL` resolves to instead of the test data.
    monkeypatch.setattr(scheduler, "SessionLocal", TestingSessionLocal)
    client.post("/portfolio/accounts", json={"name": "Alice's Portfolio"})
    second_client.post("/portfolio/accounts", json={"name": "Bob's Portfolio"})

    generated = await scheduler.run_weekly_reports_once()

    # 4: each client's auto-provisioned "Personal" account plus the one they explicitly created.
    assert generated == 4


@pytest.mark.asyncio
async def test_run_weekly_reports_once_persists_report_and_pdf(client, db_session, monkeypatch):
    monkeypatch.setattr(scheduler, "SessionLocal", TestingSessionLocal)
    account_id = client.post("/portfolio/accounts", json={"name": "Persisted Report"}).json()["id"]

    await scheduler.run_weekly_reports_once()

    record = db_session.scalar(select(WeeklyReport).where(WeeklyReport.portfolio_id == account_id))
    assert record is not None
    assert record.pdf_blob is not None
    assert record.pdf_blob[:4] == b"%PDF"
    assert "ai_analysis" in record.report_json
