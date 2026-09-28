"""Turns the existing, stateless alert checks (`app.alerts.service`) into a
real, proactive notification. Unlike `POST /alerts` (Phase 2's design — the
caller hand-types weights/prices/a correlation matrix into the request
body), this evaluates an account's *actual current* holdings and ingested
price history, the same account-scoped, DB-driven pattern every other
background pipeline in this app uses (`intelligence.pipeline`,
`performance.evaluation_pipeline`).

Deliberately does not evaluate factor-drift alerts here: that check needs a
stored *baseline* exposure to compare against, which nothing in this app
persists yet — inventing one would mean fabricating a comparison point, so
it's left to the existing stateless endpoint (which takes a real baseline
from the caller) rather than guessed at here.

Also raises a real "info" alert the first time a news headline appears for a
symbol the account currently holds (see `check_new_news_for_account` and
`app.live_data.fetch_news`) — real headlines, not a fabricated summary or
sentiment score.
"""

import logging

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.alerts import service
from app.core.exceptions import ExternalServiceError
from app.db.models.account import Account
from app.db.models.alert_notification import AlertNotification
from app.live_data.fetch_news import get_news
from app.market_data.portfolio_series import build_portfolio_return_series
from app.notifications.email_sender import send_email
from app.portfolio import crud

logger = logging.getLogger(__name__)


def _alert_key(alert: dict) -> str:
    # News alerts carry an explicit "key" (symbol + article id) distinct from
    # their human-readable "message", since the same headline text could in
    # theory recur for a different article; every other alert type has no
    # separate key, so it falls back to the message as before.
    return (alert.get("key") or alert["message"])[:300]


def check_new_news_for_account(db: Session, account: Account) -> list[dict]:
    """Real headlines for each symbol this account currently holds. Unlike
    the other checks here, a headline doesn't 'resolve' the way a drawdown
    does — `evaluate_and_notify_account` deliberately skips deleting these
    rows when a headline later falls out of Yahoo's latest-10 list, so a seen
    article never re-notifies just because it aged out of that window."""
    positions = crud.list_positions(db, account.id)
    symbols = sorted({position.instrument.symbol for position in positions if position.quantity != 0})

    alerts: list[dict] = []
    for symbol in symbols:
        try:
            items = get_news(symbol)
        except ExternalServiceError:
            logger.warning("Could not fetch news for %s while checking alerts for account %s", symbol, account.id)
            continue
        for item in items:
            alerts.append(
                {
                    "type": "news",
                    "severity": "info",
                    "message": f"New headline for {symbol}: {item['title']}",
                    "key": f"news:{symbol}:{item['id']}",
                }
            )
    return alerts


def evaluate_account_alerts(db: Session, account: Account) -> list[dict]:
    """Real concentration, drawdown, correlation-spike, and news alerts
    computed from this account's actual current positions and ingested price
    history."""
    positions = crud.list_positions(db, account.id)
    news_alerts = check_new_news_for_account(db, account)

    position_values = {
        position.instrument.symbol: position.quantity * position.avg_cost
        for position in positions
        if position.quantity * position.avg_cost != 0
    }
    if not position_values:
        return news_alerts

    total_value = sum(position_values.values())
    weights = {symbol: value / total_value for symbol, value in position_values.items()}
    alerts: list[dict] = list(service.check_concentration(weights))

    series = build_portfolio_return_series(db, positions)
    if series.symbols:
        subset_total = sum(weights.get(symbol, 0.0) for symbol in series.symbols) or 1.0
        normalized_weights = {symbol: weights.get(symbol, 0.0) / subset_total for symbol in series.symbols}

        returns_length = len(series.returns_by_symbol[series.symbols[0]])
        portfolio_returns = [
            sum(normalized_weights[symbol] * series.returns_by_symbol[symbol][t] for symbol in series.symbols)
            for t in range(returns_length)
        ]
        # A synthetic base-1.0 portfolio value series derived entirely from real
        # weights and real returns — the same technique used to turn any return
        # series into a drawdown-checkable price series, not a fabricated price.
        portfolio_value_series = [1.0]
        for r in portfolio_returns:
            portfolio_value_series.append(portfolio_value_series[-1] * (1 + r))
        alerts.extend(service.check_drawdown(portfolio_value_series))

    if len(series.symbols) >= 2:
        frame = pd.DataFrame(series.returns_by_symbol)
        correlation_matrix = frame.corr().to_numpy().tolist()
        alerts.extend(service.check_correlation_spike(correlation_matrix, series.symbols))

    alerts.extend(news_alerts)
    return alerts


def _send_alert_email(account: Account, alerts: list[dict]) -> None:
    lines = [f"New alert(s) for your StockNova account '{account.name}':", ""]
    for alert in alerts:
        lines.append(f"[{alert['severity'].upper()}] {alert['message']}")
    lines.append("")
    lines.append("Log in to StockNova's Alerts & Health page for the full picture.")
    body = "\n".join(lines)

    try:
        send_email(account.user.email, f"StockNova: {len(alerts)} new alert(s) on '{account.name}'", body)
    except ExternalServiceError:
        logger.warning(
            "Could not email alert notification for account %s (SMTP not configured or delivery failed)",
            account.id,
        )


def evaluate_and_notify_account(db: Session, account: Account) -> list[dict]:
    """Diffs newly-computed alerts against what's already been notified for
    this account: a condition still open from a previous run is not
    re-sent, and a condition that's disappeared has its record dropped so a
    later recurrence is treated as new again. Returns only the alerts that
    were newly notified this run.

    News alerts (alert_type == "news") are exempted from that drop-when-gone
    rule: a headline doesn't "resolve" the way a drawdown does, it just ages
    out of Yahoo's latest-10 list — dropping its row would let the exact same
    article re-notify later if it ever reappeared."""
    computed_alerts = evaluate_account_alerts(db, account)
    current_keys = {(alert["type"], _alert_key(alert)) for alert in computed_alerts}

    existing_rows = list(
        db.scalars(select(AlertNotification).where(AlertNotification.account_id == account.id))
    )
    existing_keys = {(row.alert_type, row.alert_key): row for row in existing_rows}

    for key, row in existing_keys.items():
        if key not in current_keys and row.alert_type != "news":
            db.delete(row)

    new_alerts: list[dict] = []
    for alert in computed_alerts:
        key = (alert["type"], _alert_key(alert))
        if key in existing_keys:
            continue
        db.add(
            AlertNotification(
                account_id=account.id,
                org_id=account.org_id,
                alert_type=alert["type"],
                alert_key=_alert_key(alert),
                message=alert["message"],
                severity=alert["severity"],
            )
        )
        new_alerts.append(alert)

    db.commit()

    if new_alerts:
        _send_alert_email(account, new_alerts)

    return new_alerts


def evaluate_and_notify_for_org(db: Session, org_id) -> list[dict]:
    """Scopes to every account in the caller's workspace — used by
    `POST /alerts/run_now`. A firm workspace's members share the same
    accounts, so this evaluates all of them, not just the caller's own."""
    accounts = crud.list_accounts(db, org_id)
    new_alerts: list[dict] = []
    for account in accounts:
        new_alerts.extend(evaluate_and_notify_account(db, account))
    return new_alerts
