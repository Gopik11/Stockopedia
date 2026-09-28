import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ModelPortfolioBuilderPage } from "../../pages/ModelPortfolioBuilderPage";

const buildMock = vi.fn().mockResolvedValue({
  holdings: [
    {
      symbol: "AAPL",
      name: "Apple Inc.",
      sector: "Technology",
      weight: 0.6,
      allocated_amount: 6000,
      momentum_label: "Momentum strengthening",
      momentum_probability_up: 0.62,
      volatility_label: "Volatility moderate",
      volatility_annualized: 0.22,
      regime_label: "risk-on",
      market_cap: 3_000_000_000_000,
      cap_bucket: "Large-Cap/Blue-Chip",
      trailing_pe: 28.5,
      dividend_yield_pct: 0.5,
      dividend_label: "Dividend-oriented",
      valuation_label: "Valuation appears reasonable",
      why_it_fits: "Matches your technology preference.",
      trend_volatility_summary: "Momentum has been improving with moderate volatility.",
      allocation_rationale: "Larger weight reflects the risk-parity optimizer's output.",
    },
    {
      symbol: "JPM",
      name: "JPMorgan Chase & Co.",
      sector: "Financials",
      weight: 0.4,
      allocated_amount: 4000,
      momentum_label: "Momentum neutral",
      momentum_probability_up: 0.5,
      volatility_label: "Volatility calm",
      volatility_annualized: 0.12,
      regime_label: "mean-reversion",
      market_cap: 500_000_000_000,
      cap_bucket: "Large-Cap/Blue-Chip",
      trailing_pe: 12.0,
      dividend_yield_pct: 2.8,
      dividend_label: "Dividend-oriented",
      valuation_label: "Valuation appears modest",
      why_it_fits: "Adds diversification outside technology.",
      trend_volatility_summary: "Calm, range-bound behavior recently.",
      allocation_rationale: "Smaller weight balances overall portfolio risk.",
    },
  ],
  expected_return: 0.09,
  expected_volatility: 0.18,
  universe_notes: ["Excluded (fewer than 35 days of ingested price history): XYZ."],
  unsupported_preferences: ["No valuation or sentiment data is available in this system."],
  disclaimer:
    "This model portfolio and the signals provided are for educational and informational purposes only.",
  generated_at: "2026-01-01T00:00:00Z",
});

let mockBuilderData: unknown = null;
let mockSavedProfile: unknown = null;

vi.mock("../../hooks/useModelPortfolio", () => ({
  useModelPortfolioSectors: () => ({ sectors: ["Technology", "Financials"], loading: false, error: null }),
  useModelPortfolioBuilder: () => ({ data: mockBuilderData, loading: false, error: null, build: buildMock }),
  useSavedInvestorProfile: () => ({ profile: mockSavedProfile, loading: false }),
}));

function renderPage() {
  return render(
    <MemoryRouter>
      <ModelPortfolioBuilderPage />
    </MemoryRouter>,
  );
}

describe("ModelPortfolioBuilderPage", () => {
  afterEach(() => {
    mockBuilderData = null;
    mockSavedProfile = null;
  });

  it("renders the profile form with all seven questions", () => {
    renderPage();

    expect(screen.getByText(/1\. Investment amount/)).toBeInTheDocument();
    expect(screen.getByText(/2\. Time horizon/)).toBeInTheDocument();
    expect(screen.getByText(/3\. Risk tolerance/)).toBeInTheDocument();
    expect(screen.getByText(/4\. Return expectations/)).toBeInTheDocument();
    expect(screen.getByText(/5\. Preferred sectors/)).toBeInTheDocument();
    expect(screen.getByText(/6\. Liquidity/)).toBeInTheDocument();
    expect(screen.getByText(/7\. Constraints/)).toBeInTheDocument();
    expect(screen.getAllByText("Technology").length).toBeGreaterThan(0);
  });

  it("submits the profile and builds a portfolio", async () => {
    const user = userEvent.setup();
    renderPage();

    await user.click(screen.getAllByRole("button", { name: "Technology" })[0]);
    await user.click(screen.getByRole("button", { name: /build model portfolio/i }));

    expect(buildMock).toHaveBeenCalledWith(
      expect.objectContaining({
        investment_amount: 10000,
        time_horizon: "long",
        risk_tolerance: "moderate",
        return_expectation: "balanced",
        preferred_sectors: ["Technology"],
        cap_preference: "any",
        dividend_preference: "any",
      }),
    );
  });

  it("submits real cap/dividend preferences when selected", async () => {
    const user = userEvent.setup();
    renderPage();

    await user.selectOptions(screen.getByLabelText(/Company size/i), "blue_chip");
    await user.selectOptions(screen.getByLabelText(/Dividend vs\. growth/i), "dividend");
    await user.click(screen.getByRole("button", { name: /build model portfolio/i }));

    expect(buildMock).toHaveBeenCalledWith(
      expect.objectContaining({ cap_preference: "blue_chip", dividend_preference: "dividend" }),
    );
  });

  it("prefills the form from a saved profile and shows when it was last saved", async () => {
    mockSavedProfile = {
      investment_amount: 25000,
      contribution_frequency: "monthly",
      time_horizon: "short",
      risk_tolerance: "low",
      return_expectation: "conservative",
      preferred_sectors: ["Financials"],
      avoid_sectors: [],
      liquidity_tolerance: "high",
      cap_preference: "blue_chip",
      dividend_preference: "dividend",
      notes: "Prefer stable income",
      updated_at: "2026-03-01T00:00:00Z",
    };
    const user = userEvent.setup();
    renderPage();

    expect(screen.getByText(/Loaded your saved profile from/)).toBeInTheDocument();
    expect(screen.getByDisplayValue("25000")).toBeInTheDocument();
    expect(screen.getByDisplayValue("Prefer stable income")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /build model portfolio/i }));

    expect(buildMock).toHaveBeenCalledWith(
      expect.objectContaining({
        investment_amount: 25000,
        time_horizon: "short",
        risk_tolerance: "low",
        preferred_sectors: ["Financials"],
        cap_preference: "blue_chip",
        dividend_preference: "dividend",
      }),
    );
  });

  it("renders holdings, signals, notes, and the disclaimer once a portfolio is built", async () => {
    mockBuilderData = await buildMock();
    renderPage();

    expect(screen.getByText("AAPL")).toBeInTheDocument();
    expect(screen.getByText("Momentum strengthening")).toBeInTheDocument();
    expect(screen.getByText(/Valuation appears reasonable/)).toBeInTheDocument();
    expect(screen.getAllByText(/Large-Cap\/Blue-Chip/).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/Dividend-oriented/).length).toBeGreaterThan(0);
    expect(screen.getByText("Matches your technology preference.")).toBeInTheDocument();
    expect(screen.getByText(/Excluded \(fewer than 35 days/)).toBeInTheDocument();
    expect(screen.getByText(/No valuation or sentiment data/)).toBeInTheDocument();
    expect(
      screen.getByText(/This model portfolio and the signals provided are for educational/),
    ).toBeInTheDocument();
  });
});
