import { render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { RealizedGain } from "../../api/types";
import { setActiveMarket } from "../../market/format";
import { US_MARKET, type MarketProfile } from "../../market/types";
import { TaxPage } from "../../pages/TaxPage";

const IN_MARKET: MarketProfile = {
  ...US_MARKET,
  code: "IN",
  currency: "INR",
  locale: "en-IN",
  fiscal_year_start_month: 4,
  tax_regime: "IN",
};

vi.mock("../../market/MarketProvider", () => ({ useMarket: () => IN_MARKET }));

const row = (id: number, term: "ST" | "LT", gain: number): RealizedGain => ({
  lot_close_id: id,
  account_id: 1,
  account_name: "Demat",
  registration_type: "taxable",
  symbol: `NSE:STOCK${id}`,
  qty: 10,
  date_acquired: "2025-03-10",
  date_sold: "2026-05-10",
  proceeds: 10000,
  cost_basis: 10000 - gain,
  gain_loss: gain,
  st_or_lt: term,
  wash_candidate: false,
  wash_matched_qty: null,
  wash_disallowed_estimate: null,
  ira_trap: false,
  engine_version: "in-v1-fifo-12m",
});

const useWashCandidates = vi.fn(() => ({ candidates: [row(9, "ST", -50)], loading: false, error: null, refetch: vi.fn() }));

vi.mock("../../hooks/useTax", () => ({
  useRealizedGains: () => ({
    realized: [row(1, "ST", 1500), row(2, "LT", 125000), row(3, "LT", -5000)],
    loading: false,
    error: null,
    refetch: vi.fn(),
  }),
  useWashCandidates: () => useWashCandidates(),
  useDownloadRealizedCsv: () => ({ download: vi.fn(), downloading: false, error: null }),
  useRecomputeTax: () => ({ submit: vi.fn(), submitting: false, error: null }),
  useRealizedSummary: () => ({ summary: undefined, loading: false, error: null, refetch: vi.fn() }),
  useHarvestCandidates: () => ({ harvest: undefined, loading: false, error: null, refetch: vi.fn() }),
}));

describe("TaxPage on India", () => {
  beforeEach(() => setActiveMarket(IN_MARKET));
  afterEach(() => setActiveMarket(US_MARKET));

  it("shows financial years, STCG/LTCG totals and no US wash-sale or IRA content", () => {
    render(<TaxPage />);

    expect(screen.getByRole("option", { name: /^FY \d{4}-\d{2}$/, selected: true })).toBeInTheDocument();
    expect(screen.getByText(/Indicative capital gains on listed shares/)).toBeInTheDocument();
    expect(screen.queryByText(/1099-B|IRC Section 1091|Wash-Sale/)).toBeNull();

    // Totals per term, in Indian grouping.
    expect(screen.getAllByText("1,500")).toHaveLength(2); // STCG total tile + the one STCG row
    expect(screen.getByText("1,20,000")).toBeInTheDocument();
    expect(screen.getAllByText("STCG").length).toBeGreaterThan(0);
    expect(screen.getAllByText("LTCG").length).toBeGreaterThan(0);
    expect(screen.queryByText("Wash")).toBeNull();
  });
});
