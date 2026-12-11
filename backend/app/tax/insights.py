"""Realized P&L summaries and tax-loss harvesting candidates, computed from
the FIFO lot ledger (app.tax.lots) and stored daily prices. Every figure is
a real computation over the user's own trades; the market's tax regime
(app.tax.regimes) decides the tax year and short/long-term split.
"""

import uuid
from collections import defaultdict
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.account import Account
from app.db.models.instrument import Instrument
from app.db.models.lot import Lot
from app.db.models.lot_close import LotClose
from app.db.models.price_history import PriceHistory
from app.markets.calendars import fiscal_year_start
from app.tax.regimes import get_regime

LIQUIDITY_LOOKBACK_SESSIONS = 20
MIN_AVG_DAILY_VOLUME = 10_000  # shares/day: below this, exiting quickly may move the price


def realized_summary(db: Session, org_id: uuid.UUID, year: int | None = None, account_id: int | None = None) -> dict:
    regime = get_regime()
    year = year if year is not None else fiscal_year_start(date.today())
    start, end = regime.tax_year_bounds(year)
    stmt = (
        select(LotClose, Lot, Account, Instrument)
        .join(Lot, LotClose.lot_id == Lot.id)
        .join(Account, Lot.account_id == Account.id)
        .join(Instrument, Lot.instrument_id == Instrument.id)
        .where(LotClose.org_id == org_id, LotClose.sold_at >= start, LotClose.sold_at < end)
    )
    if account_id is not None:
        stmt = stmt.where(Lot.account_id == account_id)

    totals = {"total": 0.0, "short_term": 0.0, "long_term": 0.0, "proceeds": 0.0, "cost_basis": 0.0}
    by_symbol: dict[str, dict] = defaultdict(lambda: {"realized": 0.0, "short_term": 0.0, "long_term": 0.0, "quantity": 0.0, "closes": 0})
    by_account: dict[int, dict] = {}
    for close, _lot, account, instrument in db.execute(stmt).all():
        term_key = "short_term" if close.term == "ST" else "long_term"
        totals["total"] += close.gain_loss
        totals[term_key] += close.gain_loss
        totals["proceeds"] += close.proceeds
        totals["cost_basis"] += close.cost_basis
        row = by_symbol[instrument.symbol]
        row["realized"] += close.gain_loss
        row[term_key] += close.gain_loss
        row["quantity"] += close.qty
        row["closes"] += 1
        acc = by_account.setdefault(
            account.id, {"account_id": account.id, "account_name": account.name, "realized": 0.0, "short_term": 0.0, "long_term": 0.0}
        )
        acc["realized"] += close.gain_loss
        acc[term_key] += close.gain_loss

    result = {
        "year": year,
        "year_label": regime.tax_year_label(year),
        "short_term_label": regime.short_term_label,
        "long_term_label": regime.long_term_label,
        **{key: round(value, 2) for key, value in totals.items()},
        "by_symbol": sorted(
            ({"symbol": symbol, **{k: round(v, 2) if isinstance(v, float) else v for k, v in row.items()}} for symbol, row in by_symbol.items()),
            key=lambda r: r["realized"],
        ),
        "by_account": [{k: round(v, 2) if isinstance(v, float) else v for k, v in acc.items()} for acc in by_account.values()],
        "indicative_tax": None,
    }

    # India: optional headline-rate estimate (no set-off / grandfathering).
    indicative_fn = getattr(regime, "indicative_tax", None)
    if callable(indicative_fn):
        result["indicative_tax"] = indicative_fn(result["short_term"], result["long_term"], year)

    return result


def _price_context(db: Session, instrument_id: int) -> tuple[float | None, date | None, float | None]:
    rows = list(
        db.scalars(
            select(PriceHistory)
            .where(PriceHistory.instrument_id == instrument_id)
            .order_by(PriceHistory.price_date.desc())
            .limit(LIQUIDITY_LOOKBACK_SESSIONS)
        )
    )
    if not rows:
        return None, None, None
    volumes = [row.volume for row in rows if row.volume is not None]
    avg_volume = sum(volumes) / len(volumes) if volumes else None
    return rows[0].close_price, rows[0].price_date, avg_volume


def harvest_candidates(
    db: Session, org_id: uuid.UUID, account_id: int | None = None, min_loss_pct: float = 1.0, today: date | None = None
) -> dict:
    regime = get_regime()
    today = today or date.today()
    stmt = (
        select(Lot, Account, Instrument)
        .join(Account, Lot.account_id == Account.id)
        .join(Instrument, Lot.instrument_id == Instrument.id)
        .where(Lot.org_id == org_id, Lot.status == "open", Lot.qty_open > 1e-9)
    )
    if account_id is not None:
        stmt = stmt.where(Lot.account_id == account_id)

    groups: dict[tuple[int, int], dict] = {}
    for lot, account, instrument in db.execute(stmt).all():
        group = groups.setdefault(
            (account.id, instrument.id),
            {"account": account, "instrument": instrument, "lots": []},
        )
        group["lots"].append(lot)

    candidates, skipped_no_price = [], []
    for group in groups.values():
        instrument, account = group["instrument"], group["account"]
        last, as_of, avg_volume = _price_context(db, instrument.id)
        if last is None:
            skipped_no_price.append(instrument.symbol)
            continue
        quantity = cost = st_loss = lt_loss = 0.0
        held_days = []
        for lot in group["lots"]:
            pnl = lot.qty_open * (last - lot.cost_per_share)
            quantity += lot.qty_open
            cost += lot.qty_open * lot.cost_per_share
            if regime.classify_term(lot.acquired_at.date(), today) == "ST":
                st_loss += pnl
            else:
                lt_loss += pnl
            held_days.append((today - lot.acquired_at.date()).days)
        market_value = quantity * last
        unrealized = market_value - cost
        pct = unrealized / cost * 100 if cost else 0.0
        if unrealized >= 0 or pct > -abs(min_loss_pct):
            continue
        if avg_volume is None:
            liquidity = "unknown"
        else:
            liquidity = "ok" if avg_volume >= MIN_AVG_DAILY_VOLUME else "low"
        candidates.append(
            {
                "account_id": account.id,
                "account_name": account.name,
                "symbol": instrument.symbol,
                "name": instrument.name,
                "quantity": round(quantity, 6),
                "average_cost": round(cost / quantity, 4) if quantity else 0.0,
                "last_price": last,
                "price_as_of": as_of,
                "cost_basis": round(cost, 2),
                "market_value": round(market_value, 2),
                "unrealized_loss": round(unrealized, 2),
                "unrealized_loss_pct": round(pct, 2),
                "short_term_part": round(st_loss, 2),
                "long_term_part": round(lt_loss, 2),
                "days_held_min": min(held_days),
                "days_held_max": max(held_days),
                "avg_daily_volume": round(avg_volume) if avg_volume is not None else None,
                "liquidity": liquidity,
            }
        )
    candidates.sort(key=lambda c: c["unrealized_loss"])
    return {
        "as_of": today,
        "min_loss_pct": abs(min_loss_pct),
        "short_term_label": regime.short_term_label,
        "long_term_label": regime.long_term_label,
        "rule_notes": _rule_notes(regime.code),
        "candidates": candidates,
        "skipped_no_price": sorted(set(skipped_no_price)),
    }


def _rule_notes(regime_code: str) -> list[str]:
    if regime_code == "IN":
        return [
            "Short-term capital losses can be set off against both short- and long-term gains; long-term losses only against long-term gains.",
            "Unabsorbed capital losses can be carried forward for up to 8 years, provided the return is filed on time.",
            "There is no wash-sale rule, but brokerage, STT and other charges reduce the benefit — check with your CA.",
            "Indicative tax on the Tax page uses headline STCG/LTCG rates only — not set-off, surcharge, or grandfathering.",
        ]
    return [
        "Buying the same security within 30 days before or after the sale can make the loss a wash sale (disallowed) — including in an IRA.",
        "Short-term losses offset short-term gains first; net capital losses beyond gains offset up to $3,000 of ordinary income a year.",
    ]
