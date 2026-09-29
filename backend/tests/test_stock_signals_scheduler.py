from datetime import datetime, timezone

from app.stock_signals.scheduler import seconds_until_next_run


def _utc(*args) -> datetime:
    return datetime(*args, tzinfo=timezone.utc)


def test_later_the_same_weekday():
    # Tuesday 10:00 -> Tuesday 22:00
    assert seconds_until_next_run(_utc(2026, 9, 29, 10, 0), 22) == 12 * 3600


def test_after_the_run_hour_rolls_to_the_next_day():
    # Tuesday 23:00 -> Wednesday 22:00
    assert seconds_until_next_run(_utc(2026, 9, 29, 23, 0), 22) == 23 * 3600


def test_friday_night_skips_the_weekend():
    # Friday 23:00 -> Monday 22:00
    assert seconds_until_next_run(_utc(2026, 10, 2, 23, 0), 22) == (2 * 24 + 23) * 3600


def test_never_zero_so_startup_does_not_trigger_a_run():
    # Exactly at the run hour -> the next weekday's slot, not "now".
    assert seconds_until_next_run(_utc(2026, 9, 29, 22, 0), 22) == 24 * 3600
