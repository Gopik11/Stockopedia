from datetime import date, timedelta

import pytest

from app.alerts import notifier
from app.core.exceptions import ExternalServiceError
from app.db.models.alert_notification import AlertNotification
from app.db.models.position import Position
from app.db.models.price_history import PriceHistory
from app.portfolio import crud

MIN_HISTORY_LENGTH = 40


@pytest.fixture(autouse=True)
def no_real_news_by_default(monkeypatch):
    """None of the symbols in this file (AAA/BBB/...) are real tickers, and
    these tests must never make a live network call — tests that actually
    exercise news alerts monkeypatch `notifier.get_news` themselves with a
    more specific return value, which overrides this default."""
    monkeypatch.setattr(notifier, "get_news", lambda symbol: [])


def _seed_position(db_session, account_id, symbol, quantity, avg_cost, prices=None):
    org_id = crud.get_account(db_session, account_id).org_id
    instrument = crud.get_or_create_instrument(db_session, symbol)
    db_session.add(
        Position(account_id=account_id, org_id=org_id, instrument_id=instrument.id, quantity=quantity, avg_cost=avg_cost)
    )
    db_session.commit()

    if prices is not None:
        for i, price in enumerate(prices):
            price_date = date.today() - timedelta(days=len(prices) - 1 - i)
            db_session.add(PriceHistory(instrument_id=instrument.id, price_date=price_date, close_price=float(price)))
        db_session.commit()


def _add_position_only(db_session, account_id, symbol, quantity, avg_cost):
    """Re-adds a Position for a symbol whose PriceHistory was already seeded
    earlier in the test — re-inserting the same (instrument_id, price_date)
    rows via `_seed_position` would violate PriceHistory's unique constraint."""
    org_id = crud.get_account(db_session, account_id).org_id
    instrument = crud.get_or_create_instrument(db_session, symbol)
    db_session.add(
        Position(account_id=account_id, org_id=org_id, instrument_id=instrument.id, quantity=quantity, avg_cost=avg_cost)
    )
    db_session.commit()


def _flat_prices(n=MIN_HISTORY_LENGTH, start=100.0):
    return [start] * n


def _crashing_prices(n=MIN_HISTORY_LENGTH, start=100.0):
    # Flat, then a sharp real decline well past the -15% default drawdown threshold.
    prices = [start] * (n - 5) + [start * f for f in (0.9, 0.8, 0.7, 0.65, 0.6)]
    return prices


def _get_account(client):
    return client.post("/portfolio/accounts", json={"name": "Notifier Test"}).json()["id"]


class TestEvaluateAccountAlerts:
    def test_no_positions_produces_no_alerts(self, client, db_session):
        account_id = _get_account(client)
        account = crud.get_account(db_session, account_id)
        assert notifier.evaluate_account_alerts(db_session, account) == []

    def test_concentrated_single_position_triggers_concentration_alert(self, client, db_session):
        account_id = _get_account(client)
        _seed_position(db_session, account_id, "AAA", quantity=10, avg_cost=100, prices=_flat_prices())
        account = crud.get_account(db_session, account_id)

        alerts = notifier.evaluate_account_alerts(db_session, account)
        assert any(a["type"] == "concentration" for a in alerts)

    def test_real_drawdown_triggers_drawdown_alert(self, client, db_session):
        account_id = _get_account(client)
        _seed_position(db_session, account_id, "AAA", quantity=10, avg_cost=100, prices=_crashing_prices())
        account = crud.get_account(db_session, account_id)

        alerts = notifier.evaluate_account_alerts(db_session, account)
        assert any(a["type"] == "drawdown" for a in alerts)

    def test_perfectly_correlated_symbols_trigger_correlation_alert(self, client, db_session):
        account_id = _get_account(client)
        prices = _flat_prices(60)
        # Give both symbols identical real movement so their correlation is exactly 1.0.
        moved = [100 + i * 0.5 for i in range(60)]
        _seed_position(db_session, account_id, "AAA", quantity=10, avg_cost=100, prices=moved)
        _seed_position(db_session, account_id, "BBB", quantity=10, avg_cost=100, prices=moved)
        account = crud.get_account(db_session, account_id)

        alerts = notifier.evaluate_account_alerts(db_session, account)
        assert any(a["type"] == "correlation_spike" for a in alerts)


class TestEvaluateAndNotifyAccount:
    def test_sends_email_for_new_alerts(self, client, db_session, monkeypatch):
        sent = {}
        monkeypatch.setattr(
            notifier, "send_email", lambda to, subject, body: sent.update(to=to, subject=subject, body=body)
        )
        account_id = _get_account(client)
        _seed_position(db_session, account_id, "AAA", quantity=10, avg_cost=100, prices=_flat_prices())
        account = crud.get_account(db_session, account_id)

        new_alerts = notifier.evaluate_and_notify_account(db_session, account)

        assert len(new_alerts) == 1
        assert sent["to"] == account.user.email
        assert "concentration" in sent["body"].lower() or "AAA" in sent["body"]

        rows = db_session.query(AlertNotification).filter_by(account_id=account_id).all()
        assert len(rows) == 1

    def test_does_not_resend_an_already_open_alert(self, client, db_session, monkeypatch):
        call_count = {"count": 0}
        monkeypatch.setattr(notifier, "send_email", lambda *a, **k: call_count.__setitem__("count", call_count["count"] + 1))
        account_id = _get_account(client)
        _seed_position(db_session, account_id, "AAA", quantity=10, avg_cost=100, prices=_flat_prices())
        account = crud.get_account(db_session, account_id)

        first = notifier.evaluate_and_notify_account(db_session, account)
        second = notifier.evaluate_and_notify_account(db_session, account)

        assert len(first) == 1
        assert second == []
        assert call_count["count"] == 1

    def test_resolved_alert_is_removed_and_recurrence_renotifies(self, client, db_session, monkeypatch):
        monkeypatch.setattr(notifier, "send_email", lambda *a, **k: None)
        account_id = _get_account(client)
        # Four equal positions (25% each): the concentration check is a strict
        # `>` threshold, so exactly 25% does not trigger it — a genuine no-alert
        # baseline, not just "no alert happened to fire yet".
        for symbol in ("AAA", "BBB", "CCC", "DDD"):
            _seed_position(db_session, account_id, symbol, quantity=10, avg_cost=100, prices=_flat_prices())
        account = crud.get_account(db_session, account_id)

        first = notifier.evaluate_and_notify_account(db_session, account)
        assert first == []

        # Concentrate entirely into AAA by removing the other three positions.
        for symbol in ("BBB", "CCC", "DDD"):
            position = (
                db_session.query(Position)
                .join(Position.instrument)
                .filter(Position.account_id == account_id, Position.instrument.has(symbol=symbol))
                .one()
            )
            db_session.delete(position)
        db_session.commit()

        second = notifier.evaluate_and_notify_account(db_session, account)
        assert len(second) == 1
        assert second[0]["type"] == "concentration"

        third = notifier.evaluate_and_notify_account(db_session, account)
        assert third == []  # still open, not re-sent

        # Resolve by rebalancing back to four equal positions.
        for symbol in ("BBB", "CCC", "DDD"):
            _add_position_only(db_session, account_id, symbol, quantity=10, avg_cost=100)
        fourth = notifier.evaluate_and_notify_account(db_session, account)
        assert fourth == []
        assert db_session.query(AlertNotification).filter_by(account_id=account_id).count() == 0

        # Re-concentrate: the same condition recurring should notify again, not
        # stay silently suppressed by a stale row (there isn't one — it was
        # deleted above — but this proves the full resolve-then-recur cycle).
        for symbol in ("BBB", "CCC", "DDD"):
            position = (
                db_session.query(Position)
                .join(Position.instrument)
                .filter(Position.account_id == account_id, Position.instrument.has(symbol=symbol))
                .one()
            )
            db_session.delete(position)
        db_session.commit()
        fifth = notifier.evaluate_and_notify_account(db_session, account)
        assert len(fifth) == 1
        assert fifth[0]["type"] == "concentration"

    def test_missing_smtp_config_logs_and_does_not_raise(self, client, db_session, monkeypatch):
        def raising_send_email(*args, **kwargs):
            raise ExternalServiceError("Email delivery is not configured")

        monkeypatch.setattr(notifier, "send_email", raising_send_email)
        account_id = _get_account(client)
        _seed_position(db_session, account_id, "AAA", quantity=10, avg_cost=100, prices=_flat_prices())
        account = crud.get_account(db_session, account_id)

        new_alerts = notifier.evaluate_and_notify_account(db_session, account)
        assert len(new_alerts) == 1  # the alert is still reported even though the email failed


class TestNewsAlerts:
    def test_new_headline_for_a_held_symbol_produces_a_news_alert(self, client, db_session, monkeypatch):
        monkeypatch.setattr(notifier, "send_email", lambda *a, **k: None)
        monkeypatch.setattr(
            notifier,
            "get_news",
            lambda symbol: [{"id": "art1", "title": "Real Headline"}] if symbol == "AAA" else [],
        )
        account_id = _get_account(client)
        _seed_position(db_session, account_id, "AAA", quantity=10, avg_cost=100)
        account = crud.get_account(db_session, account_id)

        alerts = notifier.evaluate_and_notify_account(db_session, account)
        news_alerts = [a for a in alerts if a["type"] == "news"]

        assert len(news_alerts) == 1
        assert news_alerts[0]["severity"] == "info"
        assert news_alerts[0]["message"] == "New headline for AAA: Real Headline"

    def test_same_headline_is_not_renotified_on_a_second_run(self, client, db_session, monkeypatch):
        monkeypatch.setattr(notifier, "send_email", lambda *a, **k: None)
        monkeypatch.setattr(notifier, "get_news", lambda symbol: [{"id": "art1", "title": "Real Headline"}])
        account_id = _get_account(client)
        _seed_position(db_session, account_id, "AAA", quantity=10, avg_cost=100)
        account = crud.get_account(db_session, account_id)

        first = notifier.evaluate_and_notify_account(db_session, account)
        second = notifier.evaluate_and_notify_account(db_session, account)

        assert len([a for a in first if a["type"] == "news"]) == 1
        assert [a for a in second if a["type"] == "news"] == []

    def test_headline_is_not_deleted_once_it_ages_out_of_the_latest_fetch(self, client, db_session, monkeypatch):
        monkeypatch.setattr(notifier, "send_email", lambda *a, **k: None)
        account_id = _get_account(client)
        _seed_position(db_session, account_id, "AAA", quantity=10, avg_cost=100)
        account = crud.get_account(db_session, account_id)

        monkeypatch.setattr(notifier, "get_news", lambda symbol: [{"id": "art1", "title": "Real Headline"}])
        notifier.evaluate_and_notify_account(db_session, account)
        assert db_session.query(AlertNotification).filter_by(account_id=account_id, alert_type="news").count() == 1

        # The article ages out of Yahoo's latest-10 — unlike a resolved
        # drawdown/concentration condition, its notification row must survive.
        monkeypatch.setattr(notifier, "get_news", lambda symbol: [])
        notifier.evaluate_and_notify_account(db_session, account)
        assert db_session.query(AlertNotification).filter_by(account_id=account_id, alert_type="news").count() == 1

        # And if it somehow reappeared, it's still recognized as already-seen.
        monkeypatch.setattr(notifier, "get_news", lambda symbol: [{"id": "art1", "title": "Real Headline"}])
        third = notifier.evaluate_and_notify_account(db_session, account)
        assert [a for a in third if a["type"] == "news"] == []

    def test_news_alert_key_is_scoped_by_symbol_and_article_id(self, client, db_session, monkeypatch):
        monkeypatch.setattr(notifier, "send_email", lambda *a, **k: None)
        monkeypatch.setattr(
            notifier,
            "get_news",
            lambda symbol: [{"id": "same-id", "title": f"Headline for {symbol}"}],
        )
        account_id = _get_account(client)
        _seed_position(db_session, account_id, "AAA", quantity=10, avg_cost=100)
        _add_position_only(db_session, account_id, "BBB", quantity=10, avg_cost=100)
        account = crud.get_account(db_session, account_id)

        alerts = notifier.evaluate_and_notify_account(db_session, account)
        news_alerts = [a for a in alerts if a["type"] == "news"]

        # Same article "id" from two different symbols must not collide.
        assert len(news_alerts) == 2
        assert {a["key"] for a in news_alerts} == {"news:AAA:same-id", "news:BBB:same-id"}


class TestRunNowEndpoint:
    def test_router_run_now_returns_new_alerts_and_requires_auth(self, client, raw_client, db_session, monkeypatch):
        monkeypatch.setattr(notifier, "send_email", lambda *a, **k: None)
        account_id = _get_account(client)
        _seed_position(db_session, account_id, "AAA", quantity=10, avg_cost=100, prices=_flat_prices())

        response = client.post("/alerts/run_now")
        assert response.status_code == 200
        assert len(response.json()["new_alerts"]) == 1

        assert raw_client.post("/alerts/run_now").status_code == 401
