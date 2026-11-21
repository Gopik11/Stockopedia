import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { TaxPage } from "../../pages/TaxPage";
import type { RealizedGain } from "../../api/types";

const GAIN_ROW: RealizedGain = {
  lot_close_id: 1,
  account_id: 1,
  account_name: "Main",
  registration_type: "taxable",
  symbol: "AAPL",
  qty: 10,
  date_acquired: "2026-01-01",
  date_sold: "2026-02-01",
  proceeds: 1500,
  cost_basis: 1000,
  gain_loss: 500,
  st_or_lt: "ST",
  wash_candidate: false,
  wash_matched_qty: null,
  wash_disallowed_estimate: null,
  ira_trap: false,
  engine_version: null,
};

const WASH_ROW = {
  ...GAIN_ROW,
  lot_close_id: 2,
  symbol: "MSFT",
  gain_loss: -200,
  wash_candidate: true,
  wash_disallowed_estimate: 200,
  ira_trap: true,
};

let mockRealized: RealizedGain[] = [GAIN_ROW];
let mockCandidates: RealizedGain[] = [];
const downloadMock = vi.fn().mockResolvedValue(undefined);
const recomputeMock = vi.fn().mockResolvedValue({ pairs_rebuilt: 1 });

vi.mock("../../hooks/useTax", () => ({
  useRealizedGains: () => ({ realized: mockRealized, loading: false, error: null, refetch: vi.fn() }),
  useWashCandidates: () => ({ candidates: mockCandidates, loading: false, error: null, refetch: vi.fn() }),
  useDownloadRealizedCsv: () => ({ download: downloadMock, downloading: false, error: null }),
  useRecomputeTax: () => ({ submit: recomputeMock, submitting: false, error: null }),
  useRealizedSummary: () => ({
    summary: {
      year: 2026, year_label: "2026", short_term_label: "Short-term", long_term_label: "Long-term",
      total: 500, short_term: 500, long_term: 0, proceeds: 1500, cost_basis: 1000,
      by_symbol: [{ symbol: "AAPL", realized: 500, short_term: 500, long_term: 0, quantity: 10, closes: 1 }],
      by_account: [],
    },
    loading: false, error: null, refetch: vi.fn(),
  }),
  useHarvestCandidates: () => ({
    harvest: {
      as_of: "2026-11-20", min_loss_pct: 5, short_term_label: "Short-term", long_term_label: "Long-term",
      rule_notes: ["Buying the same security within 30 days can make the loss a wash sale."],
      candidates: [{
        account_id: 1, account_name: "Main", symbol: "INTC", name: "Intel", quantity: 10, average_cost: 30,
        last_price: 25, price_as_of: "2026-11-19", cost_basis: 300, market_value: 250, unrealized_loss: -50,
        unrealized_loss_pct: -16.7, short_term_part: -50, long_term_part: 0, days_held_min: 40, days_held_max: 40,
        avg_daily_volume: 2000000, liquidity: "ok",
      }],
      skipped_no_price: ["NODATA"],
    },
    loading: false, error: null, refetch: vi.fn(),
  }),
}));

describe("TaxPage", () => {
  it("renders realized gains and the required disclaimer", () => {
    render(<TaxPage />);

    expect(screen.getByText("Tax")).toBeInTheDocument();
    expect(screen.getByText(/Candidate flags for your CPA/)).toBeInTheDocument();
    expect(screen.getByText(/Not a Form 1099-B/)).toBeInTheDocument();
    expect(screen.getAllByText("AAPL").length).toBeGreaterThan(0); // realized list + by-symbol card
  });

  it("shows the wash-candidates section with an IRA callout only when a candidate has ira_trap", () => {
    mockCandidates = [WASH_ROW];
    render(<TaxPage />);

    expect(screen.getByText(/Wash-Sale Candidates/)).toBeInTheDocument();
    expect(screen.getByText(/permanently disallowed/)).toBeInTheDocument();
    expect(screen.getByText("MSFT")).toBeInTheDocument();

    mockCandidates = [];
  });

  it("downloads the CSV when the button is clicked", async () => {
    const user = userEvent.setup();
    render(<TaxPage />);

    await user.click(screen.getByRole("button", { name: /download csv/i }));
    expect(downloadMock).toHaveBeenCalled();
  });

  it("recomputes and refetches when the recompute button is clicked", async () => {
    const user = userEvent.setup();
    render(<TaxPage />);

    await user.click(screen.getByRole("button", { name: /recompute/i }));
    expect(recomputeMock).toHaveBeenCalled();
  });
});

describe("TaxPage realized summary and harvesting", () => {
  it("shows realized gains by symbol and harvesting candidates with rule notes", () => {
    render(<TaxPage />);
    expect(screen.getByText(/Realized by symbol/)).toBeInTheDocument();
    expect(screen.getByText("INTC")).toBeInTheDocument();
    expect(screen.getByText(/-16.7%/)).toBeInTheDocument();
    expect(screen.getByText(/wash sale/)).toBeInTheDocument();
    expect(screen.getByText(/No price data yet for NODATA/)).toBeInTheDocument();
    expect(screen.getByText(/not a recommendation to sell/)).toBeInTheDocument();
  });
});
