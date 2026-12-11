import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { TaxPage } from "../../pages/TaxPage";

const IN_MARKET = {
  code: "IN",
  name: "India",
  currency: "INR",
  locale: "en-IN",
  fiscal_year_start_month: 4,
  tax_regime: "IN",
  brand_name: "StockNova India",
};

vi.mock("../../market/MarketProvider", () => ({ useMarket: () => IN_MARKET }));

vi.mock("../../hooks/useTax", () => ({
  useRealizedGains: () => ({ realized: [], loading: false, error: null, refetch: vi.fn() }),
  useWashCandidates: () => ({ candidates: [], loading: false, error: null, refetch: vi.fn() }),
  useDownloadRealizedCsv: () => ({ download: vi.fn(), downloading: false, error: null }),
  useDownloadSchedule112aCsv: () => ({ download: vi.fn(), downloading: false, error: null }),
  useRecomputeTax: () => ({ submit: vi.fn(), submitting: false, error: null }),
  useRealizedSummary: () => ({
    summary: {
      year: 2026,
      year_label: "FY 2026-27",
      short_term_label: "STCG",
      long_term_label: "LTCG",
      total: 0,
      short_term: 0,
      long_term: 0,
      proceeds: 0,
      cost_basis: 0,
      by_symbol: [],
      by_account: [],
      indicative_tax: {
        short_term_rate: 0.2,
        long_term_rate: 0.125,
        long_term_exemption: 125000,
        short_term_tax: 0,
        long_term_tax: 0,
        total_tax: 0,
        notes: ["Finance (No. 2) Act 2024"],
      },
    },
    loading: false,
    error: null,
    refetch: vi.fn(),
  }),
  useHarvestCandidates: () => ({ harvest: null, loading: false, error: null, refetch: vi.fn() }),
}));

describe("TaxPage India", () => {
  it("shows India disclaimer and Schedule 112A button", () => {
    render(<TaxPage />);
    expect(screen.getByText(/Indicative capital gains/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Schedule 112A CSV/i })).toBeInTheDocument();
  });
});
