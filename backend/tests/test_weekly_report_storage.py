from datetime import date, timedelta

from app.reports.repository import WeeklyReportRepository, to_read
from tests.conftest import org_id_of, user_id_of


def test_upsert_creates_then_updates(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Repo Test"}).json()["id"]
    user_id = user_id_of(client)
    org_id = org_id_of(client)
    repository = WeeklyReportRepository(db_session)

    created = repository.upsert(
        user_id=user_id, org_id=org_id, portfolio_id=account_id, week_start=date(2026, 1, 5), week_end=date(2026, 1, 11),
        report_json={"summary": {"total_return": 0.01}},
    )
    assert created.report_json["summary"]["total_return"] == 0.01

    updated = repository.upsert(
        user_id=user_id, org_id=org_id, portfolio_id=account_id, week_start=date(2026, 1, 5), week_end=date(2026, 1, 11),
        report_json={"summary": {"total_return": 0.02}}, pdf_blob=b"%PDF-fake",
    )

    assert updated.id == created.id
    assert updated.report_json["summary"]["total_return"] == 0.02
    assert updated.pdf_blob == b"%PDF-fake"


def test_get_latest_returns_the_most_recent_week(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Latest Test"}).json()["id"]
    user_id = user_id_of(client)
    org_id = org_id_of(client)
    repository = WeeklyReportRepository(db_session)

    repository.upsert(
        user_id=user_id, org_id=org_id, portfolio_id=account_id, week_start=date(2026, 1, 5), week_end=date(2026, 1, 11),
        report_json={},
    )
    repository.upsert(
        user_id=user_id, org_id=org_id, portfolio_id=account_id, week_start=date(2026, 1, 12), week_end=date(2026, 1, 18),
        report_json={},
    )

    latest = repository.get_latest(account_id, org_id)

    assert latest.week_end == date(2026, 1, 18)


def test_get_latest_with_no_reports_returns_none(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Empty Latest"}).json()["id"]
    org_id = org_id_of(client)

    assert WeeklyReportRepository(db_session).get_latest(account_id, org_id) is None


def test_get_history_respects_limit(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "History Test"}).json()["id"]
    user_id = user_id_of(client)
    org_id = org_id_of(client)
    repository = WeeklyReportRepository(db_session)

    for i in range(5):
        repository.upsert(
            user_id=user_id, org_id=org_id, portfolio_id=account_id,
            week_start=date(2026, 1, 5) + timedelta(weeks=i),
            week_end=date(2026, 1, 11) + timedelta(weeks=i),
            report_json={},
        )

    history = repository.get_history(account_id, org_id, limit=3)

    assert len(history) == 3


def test_to_read_reports_has_pdf_flag_correctly(client, db_session):
    account_id = client.post("/portfolio/accounts", json={"name": "Read Test"}).json()["id"]
    user_id = user_id_of(client)
    org_id = org_id_of(client)
    repository = WeeklyReportRepository(db_session)

    without_pdf = repository.upsert(
        user_id=user_id, org_id=org_id, portfolio_id=account_id, week_start=date(2026, 1, 5), week_end=date(2026, 1, 11),
        report_json={"summary": {}},
    )
    read = to_read(without_pdf)
    assert read.has_pdf is False
    assert read.report == {"summary": {}}

    with_pdf = repository.upsert(
        user_id=user_id, org_id=org_id, portfolio_id=account_id, week_start=date(2026, 1, 12), week_end=date(2026, 1, 18),
        report_json={}, pdf_blob=b"%PDF-x",
    )
    assert to_read(with_pdf).has_pdf is True
