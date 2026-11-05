import { afterEach, describe, expect, it } from "vitest";
import {
  fiscalYearLabel,
  formatCompactMoney,
  formatMoney,
  formatNumber,
  setActiveMarket,
} from "../../market/format";
import { US_MARKET, type MarketProfile } from "../../market/types";

const IN_MARKET: MarketProfile = {
  ...US_MARKET,
  code: "IN",
  brand_name: "StockNova India",
  currency: "INR",
  locale: "en-IN",
  timezone: "Asia/Kolkata",
  fiscal_year_start_month: 4,
  benchmark: { symbol: "NIFTY50", label: "NIFTY 50" },
};

describe("market formatting", () => {
  afterEach(() => setActiveMarket(US_MARKET));

  it("reproduces the US strings the app showed before", () => {
    setActiveMarket(US_MARKET);
    const old = (v: number) => v.toLocaleString("en-US", { maximumFractionDigits: 2 });
    expect(formatNumber(1234567.891, { maximumFractionDigits: 2 })).toBe(old(1234567.891));
    expect(formatNumber(1234567.891, { maximumFractionDigits: 2 })).toBe("1,234,567.89");
    // StockDetail price/EPS: was `$${value.toFixed(2)}`
    expect(formatMoney(1234.5, { minimumFractionDigits: 2, maximumFractionDigits: 2, useGrouping: false })).toBe("$1234.50");
    // Market cap: was `$${value.toLocaleString(undefined, { notation: "compact", maximumFractionDigits: 2 })}`
    expect(formatCompactMoney(1_234_000_000_000)).toBe("$1.23T");
    expect(formatCompactMoney(45_600_000)).toBe("$45.6M");
    // Pricing / MRR: was `$${(cents / 100).toLocaleString()}`
    expect(formatMoney(19, { currency: "usd", minimumFractionDigits: 0, maximumFractionDigits: 2 })).toBe("$19");
    expect(formatMoney(19.99, { currency: "usd", minimumFractionDigits: 0, maximumFractionDigits: 2 })).toBe("$19.99");
    // Model portfolio: was toLocaleString(..., { style: "currency", currency: "USD", maximumFractionDigits: 0 })
    expect(formatMoney(25000, { maximumFractionDigits: 0 })).toBe("$25,000");
    expect(fiscalYearLabel(new Date(2026, 10, 4))).toBe("2026");
  });

  it("formats India in rupees with lakh/crore grouping", () => {
    setActiveMarket(IN_MARKET);
    expect(formatNumber(1234567.891, { maximumFractionDigits: 2 })).toBe("12,34,567.89");
    expect(formatMoney(1234567.5)).toBe("₹12,34,567.50");
    expect(formatCompactMoney(1_234_567)).toBe("₹12.35 L");
    expect(formatCompactMoney(123_456_789)).toBe("₹12.35 Cr");
    expect(formatCompactMoney(-2_500_000)).toBe("-₹25 L");
    expect(formatCompactMoney(45_000)).toBe("₹45,000.00");
  });

  it("labels the Indian financial year April to March", () => {
    setActiveMarket(IN_MARKET);
    expect(fiscalYearLabel(new Date(2026, 10, 4))).toBe("FY 2026-27");
    expect(fiscalYearLabel(new Date(2027, 1, 1))).toBe("FY 2026-27");
    expect(fiscalYearLabel(new Date(2026, 3, 1))).toBe("FY 2026-27");
    expect(fiscalYearLabel(new Date(2026, 2, 31))).toBe("FY 2025-26");
    expect(fiscalYearLabel(new Date(2099, 5, 1))).toBe("FY 2099-00");
  });
});
