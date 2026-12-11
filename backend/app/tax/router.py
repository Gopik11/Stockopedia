"""Tax-lot endpoints: FIFO realized gains and, where the market's tax regime
has them (US), wash-sale *candidates* — see app.tax.regimes. Not tax software. Not investment advice. Every figure here is a
candidate for the account holder's CPA, not a determination under IRC
Section 1091 and not a Form 1099-B — the broker's own tax documents govern.

Reads (lots/realized/wash-candidates/CSV) use `get_current_org_id`, so a
`viewer` can see everything; the one write (`recompute`) uses
`require_write_access`, matching every other writer-only endpoint in this
codebase."""

import csv
import io
import uuid
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.responses import Response

from app.auth.dependencies import get_current_org_id, require_write_access
from app.db.models.account import Account
from app.db.models.instrument import Instrument
from app.db.models.lot import Lot
from app.db.models.lot_close import LotClose
from app.db.session import get_db
from app.markets.calendars import fiscal_year_start
from app.tax import insights
from app.tax.regimes import get_regime
from app.tax.schemas import (
    HarvestCandidatesResponse,
    RealizedSummary,
    LotRead,
    RealizedGainRead,
    RealizedGainsResponse,
    RecomputeResponse,
    TaxRegimeRead,
    WashCandidatesResponse,
)
from app.tax.service import recompute_org

router = APIRouter(prefix="/tax", tags=["tax"])


def _realized_query(org_id: uuid.UUID, year: int | None, account_id: int | None, wash_only: bool):
    stmt = (
        select(LotClose, Lot, Account, Instrument)
        .join(Lot, LotClose.lot_id == Lot.id)
        .join(Account, Lot.account_id == Account.id)
        .join(Instrument, Lot.instrument_id == Instrument.id)
        .where(LotClose.org_id == org_id)
        .order_by(LotClose.sold_at)
    )
    if account_id is not None:
        stmt = stmt.where(Lot.account_id == account_id)
    if year is not None:
        # A calendar year in the US; the April-March financial year in India.
        start, end = get_regime().tax_year_bounds(year)
        stmt = stmt.where(LotClose.sold_at >= start, LotClose.sold_at < end)
    if wash_only:
        stmt = stmt.where(LotClose.wash_candidate.is_(True))
    return stmt


def _to_realized_read(close: LotClose, account: Account, instrument: Instrument) -> RealizedGainRead:
    return RealizedGainRead(
        lot_close_id=close.id,
        account_id=account.id,
        account_name=account.name,
        registration_type=account.registration_type,
        symbol=instrument.symbol,
        qty=close.qty,
        date_acquired=close.acquired_at.date(),
        date_sold=close.sold_at.date(),
        proceeds=close.proceeds,
        cost_basis=close.cost_basis,
        gain_loss=close.gain_loss,
        st_or_lt=close.term,
        wash_candidate=close.wash_candidate,
        wash_matched_qty=close.wash_matched_qty,
        wash_disallowed_estimate=close.wash_disallowed_estimate,
        ira_trap=close.ira_trap,
        engine_version=close.engine_version,
    )


@router.get("/lots", response_model=list[LotRead])
def list_lots(
    account_id: int | None = None,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
) -> list[LotRead]:
    stmt = select(Lot, Instrument).join(Instrument, Lot.instrument_id == Instrument.id).where(Lot.org_id == org_id)
    if account_id is not None:
        stmt = stmt.where(Lot.account_id == account_id)
    rows = db.execute(stmt.order_by(Lot.acquired_at)).all()
    return [
        LotRead(
            id=lot.id,
            account_id=lot.account_id,
            instrument_id=lot.instrument_id,
            symbol=instrument.symbol,
            qty_open=lot.qty_open,
            qty_original=lot.qty_original,
            cost_per_share=lot.cost_per_share,
            acquired_at=lot.acquired_at,
            status=lot.status,
        )
        for lot, instrument in rows
    ]


@router.get("/realized", response_model=RealizedGainsResponse)
def get_realized(
    year: int | None = None,
    account_id: int | None = None,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
) -> RealizedGainsResponse:
    rows = db.execute(_realized_query(org_id, year, account_id, wash_only=False)).all()
    return RealizedGainsResponse(
        org_id=org_id,
        year=year,
        realized=[_to_realized_read(close, account, instrument) for close, _lot, account, instrument in rows],
    )


@router.get("/wash-candidates", response_model=WashCandidatesResponse)
def get_wash_candidates(
    year: int | None = None,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
) -> WashCandidatesResponse:
    rows = db.execute(_realized_query(org_id, year, account_id=None, wash_only=True)).all()
    return WashCandidatesResponse(
        org_id=org_id,
        year=year,
        candidates=[_to_realized_read(close, account, instrument) for close, _lot, account, instrument in rows],
    )


@router.get("/realized.csv")
def get_realized_csv(
    year: int | None = None,
    account_id: int | None = None,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
) -> Response:
    rows = db.execute(_realized_query(org_id, year, account_id, wash_only=False)).all()

    buffer = io.StringIO()
    buffer.write(get_regime().csv_disclaimer + "\n")
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "account_name", "registration_type", "symbol", "qty", "date_acquired", "date_sold",
            "proceeds", "cost_basis", "gain_loss", "st_or_lt", "wash_candidate", "wash_matched_qty",
            "wash_disallowed_estimate", "ira_trap", "engine_version", "price_as_of",
        ]
    )
    generated_as_of = date.today().isoformat()
    for close, _lot, account, instrument in rows:
        writer.writerow(
            [
                account.name,
                account.registration_type,
                instrument.symbol,
                close.qty,
                close.acquired_at.date().isoformat(),
                close.sold_at.date().isoformat(),
                close.proceeds,
                close.cost_basis,
                close.gain_loss,
                close.term,
                close.wash_candidate,
                close.wash_matched_qty if close.wash_matched_qty is not None else "",
                close.wash_disallowed_estimate if close.wash_disallowed_estimate is not None else "",
                close.ira_trap,
                close.engine_version or "",
                generated_as_of,
            ]
        )

    filename = f"realized-gains-{year}.csv" if year is not None else "realized-gains.csv"
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/schedule-112a.csv")
def get_schedule_112a_csv(
    year: int | None = None,
    account_id: int | None = None,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
) -> Response:
    """India Schedule 112A *worksheet* CSV for listed equity LTCG (s.112A).

    Not a filed form. FMV as on 31-Jan-2018 is left blank until a price source
    is wired; cost of acquisition is the FIFO ledger cost (no grandfathering).
    STCG rows are omitted — only long-term disposals appear.
    """
    regime = get_regime()
    if getattr(regime, "code", None) != "IN":
        raise HTTPException(
            status_code=400,
            detail="Schedule 112A export is only available on the India tax regime.",
        )
    if year is None:
        year = fiscal_year_start(date.today())

    rows = db.execute(_realized_query(org_id, year, account_id, wash_only=False)).all()

    buffer = io.StringIO()
    buffer.write(
        "Indicative Schedule 112A worksheet only — not a filed statement. "
        "FIFO cost basis without 31-Jan-2018 FMV grandfathering; no set-off, STT, surcharge or cess. "
        "Have your CA review before use.\n"
    )
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "s_no",
            "isin",
            "share_name",
            "symbol",
            "number_of_shares",
            "sale_date",
            "sale_value",
            "cost_of_acquisition",
            "fmv_31_jan_2018",
            "expenditure_on_transfer",
            "long_term_capital_gain",
            "account_name",
            "engine_version",
        ]
    )
    s_no = 0
    for close, _lot, account, instrument in rows:
        if (close.term or "").upper() != "LT":
            continue
        s_no += 1
        isin = getattr(instrument, "isin", None) or ""
        writer.writerow(
            [
                s_no,
                isin,
                instrument.name,
                instrument.symbol,
                close.qty,
                close.sold_at.date().isoformat(),
                close.proceeds,
                close.cost_basis,
                "",
                "",
                close.gain_loss,
                account.name,
                close.engine_version or "",
            ]
        )

    filename = f"schedule-112a-FY{year}-{year + 1}.csv"
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/regime", response_model=TaxRegimeRead)
def get_tax_regime(year: int | None = None, org_id: uuid.UUID = Depends(get_current_org_id)) -> TaxRegimeRead:
    """How this deployment's tax figures are computed, for the Tax page's
    labels and notes. `year` defaults to the current tax year."""
    regime = get_regime()
    if year is None:
        year = fiscal_year_start(date.today())
    start, end = regime.tax_year_bounds(year)
    return TaxRegimeRead(
        code=regime.code,
        lot_method=regime.lot_method,
        has_wash_sales=regime.has_wash_sales,
        short_term_label=regime.short_term_label,
        long_term_label=regime.long_term_label,
        disclaimer=regime.disclaimer,
        year=year,
        year_label=regime.tax_year_label(year),
        year_start=start,
        year_end=end - timedelta(days=1),
    )


@router.post("/recompute", response_model=RecomputeResponse)
def recompute(db: Session = Depends(get_db), org_id: uuid.UUID = Depends(require_write_access)) -> RecomputeResponse:
    pairs_rebuilt = recompute_org(db, org_id)
    return RecomputeResponse(pairs_rebuilt=pairs_rebuilt)


@router.get("/realized-summary", response_model=RealizedSummary)
def get_realized_summary(
    year: int | None = None,
    account_id: int | None = None,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
) -> RealizedSummary:
    """Realized P&L for a tax year (default: the current one), split short-
    and long-term, by symbol and by account."""
    return RealizedSummary(**insights.realized_summary(db, org_id, year, account_id))


@router.get("/harvest-candidates", response_model=HarvestCandidatesResponse)
def get_harvest_candidates(
    account_id: int | None = None,
    min_loss_pct: float = 1.0,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
) -> HarvestCandidatesResponse:
    """Open positions at a loss of at least `min_loss_pct`, with what selling
    today would realize (by short/long-term lot), holding periods and a
    liquidity check. Information for planning, not a recommendation to sell."""
    return HarvestCandidatesResponse(**insights.harvest_candidates(db, org_id, account_id, min_loss_pct))
