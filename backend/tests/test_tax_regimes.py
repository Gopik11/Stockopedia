"""Tax regimes: US rules unchanged; India's LTCG >12 months, rates, FY Apr–Mar."""

from datetime import date, datetime, timezone

import pytest

from app.tax.regimes import REGIMES, get_regime
from app.tax.regimes.india import IndiaTaxRegime
from app.tax.regimes.us import USTaxRegime
from app.tax.wash_sale import ENGINE_VERSION
from tests.test_tax_router import _buy, _sell

US, IN = REGIMES["US"], REGIMES["IN"]


def test_each_market_gets_its_regime(market):
    market("US")
    assert isinstance(get_regime(), USTaxRegime)
    market("IN")
    assert isinstance(get_regime(), IndiaTaxRegime)


def test_us_rules_are_exactly_the_previous_ones():
    assert US.classify_term(date(2025, 1, 1), date(2026, 1, 1)) == "ST"  # 365 days
    assert US.classify_term(date(2025, 1, 1), date(2026, 1, 2)) == "LT"
    assert US.has_wash_sales and US.engine_version == ENGINE_VERSION
    assert US.tax_year_bounds(2026) == (date(2026, 1, 1), date(2027, 1, 1))
    assert US.tax_year_label(2026) == "2026"


@pytest.mark.parametrize(
    "acquired,sold,term",
    [
        (date(2025, 4, 1), date(2026, 4, 1), "ST"),
        (date(2025, 4, 1), date(2026, 4, 2), "LT"),
        (date(2024, 2, 29), date(2025, 2, 28), "ST"),
        (date(2024, 2, 29), date(2025, 3, 1), "LT"),
        (date(2025, 6, 15), date(2025, 12, 31), "ST"),
    ],
)
def test_india_long_term_means_held_more_than_12_months(acquired, sold, term):
    assert IN.classify_term(acquired, sold) == term


def test_india_handles_ledger_timestamps():
    acquired = datetime(2025, 4, 1, 10, 0, tzinfo=timezone.utc)
    assert IN.classify_term(acquired, datetime(2026, 4, 1, 9, 0, tzinfo=timezone.utc)) == "ST"
    assert IN.classify_term(acquired, datetime(2026, 4, 2, 9, 0, tzinfo=timezone.utc)) == "LT"


def test_india_financial_year_and_no_wash_sales():
    assert not IN.has_wash_sales
    assert IN.tax_year_bounds(2026) == (date(2026, 4, 1), date(2027, 4, 1))
    assert IN.tax_year_label(2026) == "FY 2026-27"
    assert [p.effective_from for p in IN.rate_periods] == [date(2018, 4, 1), date(2024, 7, 23)]
    # Post-2024 period carries headline rates for indicative tax only.
    latest = IN.rate_periods[-1]
    assert latest.short_term_rate == pytest.approx(0.20)
    assert latest.long_term_rate == pytest.approx(0.125)
    assert latest.long_term_exemption == pytest.approx(125_000.0)


def _account(client, name):
    return client.post("/portfolio/accounts", json={"name": name}).json()["id"]


def test_india_realized_gains_use_stcg_ltcg_and_the_financial_year(client, market):
    market("IN")
    acc = _account(client, "Demat")
    _buy(client, acc, "NSE:TCS", 10, 3000.0, "2025-03-10")
    _sell(client, acc, "NSE:TCS", 4, 3500.0, "2026-03-10")  # exactly 12 months: STCG, FY 2025-26
    _sell(client, acc, "NSE:TCS", 6, 3600.0, "2026-04-20")  # LTCG, FY 2026-27

    fy_2025 = client.get("/tax/realized", params={"year": 2025}).json()["realized"]
    fy_2026 = client.get("/tax/realized", params={"year": 2026}).json()["realized"]

    assert [(r["qty"], r["st_or_lt"]) for r in fy_2025] == [(4, "ST")]
    assert len(fy_2026) == 1
    assert fy_2026[0]["st_or_lt"] == "LT"
    assert fy_2026[0]["qty"] == pytest.approx(6)
    assert fy_2026[0]["engine_version"] == "in-v1-fifo-12m-rates"
    assert fy_2026[0]["gain_loss"] == pytest.approx(6 * 600.0)


def test_india_never_flags_wash_sales(client, market):
    market("IN")
    acc = _account(client, "Demat")
    _buy(client, acc, "NSE:INFY", 10, 1800.0, "2026-05-04")
    _sell(client, acc, "NSE:INFY", 10, 1500.0, "2026-06-01")
    _buy(client, acc, "NSE:INFY", 10, 1520.0, "2026-06-05")

    assert client.get("/tax/wash-candidates").json()["candidates"] == []
    realized = client.get("/tax/realized").json()["realized"]
    assert realized[0]["wash_candidate"] is False


def test_us_still_flags_the_same_pattern(client, market):
    market("US")
    acc = _account(client, "Taxable")
    _buy(client, acc, "INTC", 10, 30.0, "2026-05-04")
    _sell(client, acc, "INTC", 10, 25.0, "2026-06-01")
    _buy(client, acc, "INTC", 10, 26.0, "2026-06-05")
    assert len(client.get("/tax/wash-candidates").json()["candidates"]) == 1


def test_regime_endpoint_and_csv_disclaimer(client, market):
    market("IN")
    body = client.get("/tax/regime", params={"year": 2026}).json()
    assert body["code"] == "IN" and body["has_wash_sales"] is False
    assert (body["short_term_label"], body["long_term_label"]) == ("STCG", "LTCG")
    assert (body["year_label"], body["year_start"], body["year_end"]) == ("FY 2026-27", "2026-04-01", "2027-03-31")
    assert "Schedule 112A" in client.get("/tax/realized.csv").text.splitlines()[0]

    market("US")
    body = client.get("/tax/regime", params={"year": 2026}).json()
    assert (body["code"], body["year_label"], body["year_end"]) == ("US", "2026", "2026-12-31")
    assert "1099-B" in client.get("/tax/realized.csv").text.splitlines()[0]


def test_regime_endpoint_defaults_to_the_current_tax_year(client, market):
    market("IN")
    body = client.get("/tax/regime").json()
    start = date.fromisoformat(body["year_start"])
    assert start.month == 4 and start <= date.today() <= date.fromisoformat(body["year_end"])
