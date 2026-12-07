import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { CorrelationStressPage } from "../../pages/CorrelationStressPage";

vi.mock("../../hooks/usePortfolio", () => ({
  useAccounts: () => ({
    accounts: [{ id: 1, name: "Main", broker: null, base_currency: "USD", created_at: "2026-01-01T00:00:00Z" }],
    loading: false,
    error: null,
    refetch: vi.fn(),
  }),
}));

const REAL_RETURNS_BY_SYMBOL = { AAPL: [0.01, -0.01, 0.02], MSFT: [0.005, 0.01, -0.005] };
const REAL_WEIGHTS = { AAPL: 1000, MSFT: 2000 };

vi.mock("../../hooks/usePortfolioData", () => ({
  usePortfolioData: () => ({
    portfolioData: {
      symbols: ["AAPL", "MSFT"],
      prices_by_symbol: { AAPL: [100, 101, 102], MSFT: [200, 201, 202] },
      dates_by_symbol: { AAPL: ["2026-01-01", "2026-01-02", "2026-01-05"], MSFT: ["2026-01-01", "2026-01-02", "2026-01-05"] },
      returns_by_symbol: REAL_RETURNS_BY_SYMBOL,
      factor_returns: { market: [0.0075, 0.0, 0.0075] },
      weights: REAL_WEIGHTS,
      skipped_symbols: [],
      min_history_length: 35,
    },
    loading: false,
    error: null,
    refresh: vi.fn(),
  }),
}));

const compute = vi.fn().mockResolvedValue({
  correlation_forecasts: [],
  stress_propagation: {
    shock_symbol: "AAPL",
    shock_pct: -0.1,
    position_impacts: {},
    portfolio_impact_pct: 0,
  },
});

vi.mock("../../hooks/usePredictive", () => ({
  useStressForecast: () => ({
    data: null,
    loading: false,
    error: null,
    compute,
  }),
}));

describe("CorrelationStressPage", () => {
  it("runs the simulation against real held-position returns and weights once an account is selected", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <CorrelationStressPage />
      </MemoryRouter>,
    );

    // Page defaults to Holdings and auto-selects the first account — no manual combobox pick required.
    expect(await screen.findByText(/Using real returns and cost-basis weights for 2 held symbols/)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /run stress simulation/i }));

    expect(compute).toHaveBeenCalledWith({
      returns_by_symbol: REAL_RETURNS_BY_SYMBOL,
      weights: REAL_WEIGHTS,
      shock_symbol: "AAPL",
      shock_pct: -0.1,
    });
  });
});
