"""Trades import with broker-style columns: Transaction_Date, Transaction_Type,
Stock_Symbol, Company_Name, Sector, Quantity, Price_INR, Exchange, Broker,
Account — plus the same details on single trades."""

import pytest

from app.db.models.account import Account
from app.db.models.instrument import Instrument
from app.markets.listings import listing_symbol

INDIA_FILE = """Transaction_Date,Transaction_Type,Stock_Symbol,Company_Name,Sector,Quantity,Price_INR,Exchange,Broker,Account
20-06-2026,Sell,RELIANCE,Reliance Industries Ltd,Energy,5,"1,450.00",NSE,Zerodha,Family Demat
15-03-2026,Buy,RELIANCE,Reliance Industries Ltd,Energy,10,1250.50,NSE,Zerodha,Family Demat
02-Apr-2026,BUY,TCS,Tata Consultancy Services,Information Technology,4,3400,BSE,Groww,Family Demat
10/05/2026,buy,INFY,Infosys Ltd,Information Technology,8,1500,,Groww,Retirement
"""


def _upload(client, text):
    return client.post("/portfolio/ingest/csv", files={"file": ("trades.csv", text.encode(), "text/csv")})


def test_listing_symbol_by_market(market):
    market("IN")
    assert listing_symbol("reliance", "NSE") == "NSE:RELIANCE"
    assert listing_symbol("TCS", "bse") == "BSE:TCS"
    assert listing_symbol("INFY", None) == "NSE:INFY"  # no exchange -> NSE, the primary
    assert listing_symbol("BSE:TCS", "NSE") == "BSE:TCS"  # an explicit prefix wins
    market("US")
    assert listing_symbol("aapl", "NASDAQ") == "AAPL"


def test_india_broker_export_imports_with_every_column(client, db_session, market):
    market("IN")
    body = _upload(client, INDIA_FILE).json()

    assert body["failed"] == 0, body["errors"]
    assert body["successful"] == 4
    # The file lists the sell before its buy; rows are recorded oldest first.
    assert sorted(body["accounts_created"]) == ["Family Demat", "Retirement"]

    reliance = db_session.query(Instrument).filter_by(symbol="NSE:RELIANCE").one()
    assert (reliance.name, reliance.sector, reliance.exchange, reliance.currency) == (
        "Reliance Industries Ltd", "Energy", "NSE", "INR",
    )
    tcs = db_session.query(Instrument).filter_by(symbol="BSE:TCS").one()
    assert (tcs.name, tcs.exchange) == ("Tata Consultancy Services", "BSE")

    family = db_session.query(Account).filter_by(name="Family Demat").one()
    assert family.broker == "Zerodha"  # first broker seen fills the account's
    trades = client.get("/portfolio/trades", params={"account_id": family.id}).json()
    by_symbol = {(t["instrument"]["symbol"], t["trade_type"]): t for t in trades}
    assert by_symbol[("NSE:RELIANCE", "SELL")]["broker"] == "Zerodha"
    assert by_symbol[("NSE:RELIANCE", "SELL")]["price"] == 1450.0  # "1,450.00"
    assert by_symbol[("BSE:TCS", "BUY")]["broker"] == "Groww"  # per trade, not per account
    assert by_symbol[("NSE:RELIANCE", "BUY")]["trade_date"].startswith("2026-03-15")  # day-first date

    summary = client.get("/portfolio/positions/summary", params={"account_id": family.id}).json()
    positions = {p["symbol"]: p for p in summary["positions"]}
    assert positions["NSE:RELIANCE"]["quantity"] == 5
    assert (positions["NSE:RELIANCE"]["name"], positions["NSE:RELIANCE"]["sector"]) == ("Reliance Industries Ltd", "Energy")


def test_existing_accounts_are_matched_by_name(client, market):
    market("IN")
    existing = client.post("/portfolio/accounts", json={"name": "Family Demat"}).json()
    body = _upload(client, INDIA_FILE).json()
    assert body["accounts_created"] == ["Retirement"]
    assert len(client.get("/portfolio/trades", params={"account_id": existing["id"]}).json()) == 3


def test_account_limit_still_applies_to_new_accounts(client, db_session, market):
    from app.db.models.organization import Organization
    from tests.conftest import org_id_of

    market("IN")
    org = db_session.get(Organization, org_id_of(client))
    org.account_limit_override = 1  # only the auto-provisioned "Personal" account
    db_session.commit()

    body = _upload(client, INDIA_FILE).json()
    assert body["successful"] == 0 and body["failed"] == 4
    assert all("Account limit reached" in e["error"] for e in body["errors"])


def test_existing_details_are_never_overwritten(client, db_session, market):
    market("IN")
    db_session.add(Instrument(symbol="NSE:RELIANCE", name="Reliance (from fundamentals)", sector="Oil & Gas"))
    db_session.commit()
    _upload(client, INDIA_FILE)
    reliance = db_session.query(Instrument).filter_by(symbol="NSE:RELIANCE").one()
    assert (reliance.name, reliance.sector) == ("Reliance (from fundamentals)", "Oil & Gas")


def test_bad_rows_report_clear_errors(client, market):
    market("IN")
    text = (
        "Transaction_Date,Transaction_Type,Stock_Symbol,Quantity,Price_INR,Account\n"
        "31-02-2026,Buy,TCS,1,3400,Demat\n"
        "01-03-2026,Hold,TCS,1,3400,Demat\n"
        "01-03-2026,Buy,TCS,one,3400,Demat\n"
        "01-03-2026,Buy,TCS,1,3400,\n"
    )
    errors = {e["row_number"]: e["error"] for e in _upload(client, text).json()["errors"]}
    assert "isn't a recognized date" in errors[2] and "DD-MM-YYYY" in errors[2]
    assert "isn't BUY or SELL" in errors[3]
    assert "quantity 'one' isn't a number" in errors[4]
    assert "no account_id or account" in errors[5]


def test_missing_required_columns_are_named(client):
    response = _upload(client, "Stock_Symbol,Quantity\nTCS,1\n")
    assert response.status_code == 422
    assert "account_id or account" in response.text and "trade_date" in response.text


def test_us_template_still_works_and_reads_month_first_dates(client, market):
    market("US")
    account_id = client.post("/portfolio/accounts", json={"name": "Taxable"}).json()["id"]
    text = f"account_id,symbol,trade_type,quantity,price,fee,trade_date\n{account_id},AAPL,BUY,10,150,1,3/4/2026\n"
    body = _upload(client, text).json()
    assert body["successful"] == 1 and body["accounts_created"] == []
    trade = client.get("/portfolio/trades", params={"account_id": account_id}).json()[0]
    assert trade["trade_date"].startswith("2026-03-04") and trade["instrument"]["symbol"] == "AAPL"


def test_single_trade_accepts_the_optional_details(client, market):
    market("IN")
    account_id = client.get("/portfolio/accounts").json()[0]["id"]
    response = client.post(
        "/portfolio/trades",
        json={
            "account_id": account_id, "symbol": "hdfcbank", "exchange": "BSE", "trade_type": "BUY",
            "quantity": 3, "price": 1650, "trade_date": "2026-11-02", "company_name": "HDFC Bank Ltd",
            "sector": "Financial Services", "broker": "Upstox",
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["instrument"]["symbol"] == "BSE:HDFCBANK" and body["instrument"]["name"] == "HDFC Bank Ltd"
    assert body["instrument"]["sector"] == "Financial Services" and body["broker"] == "Upstox"
