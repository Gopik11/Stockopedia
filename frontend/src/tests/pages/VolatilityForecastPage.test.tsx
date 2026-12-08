import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { VolatilityForecastPage } from "../../pages/VolatilityForecastPage";

vi.mock("../../hooks/usePortfolio", () => ({
  useAccounts: () => ({
    accounts: [{ id: 1, name: "Main", broker: null, base_currency: "USD", created_at: "2026-01-01T00:00:00Z" }],
    loading: false,
    error: null,
    refetch: vi.fn(),
  }),
}));

vi.mock("../../hooks/usePortfolioData", () => ({
  usePortfolioData: () => ({
    portfolioData: {
      symbols: ["AAPL"],
      prices_by_symbol: { AAPL: [100, 101, 102, 103] },
      dates_by_symbol: { AAPL: ["2026-01-01", "2026-01-02", "2026-01-05", "2026-01-06"] },
      returns_by_symbol: { AAPL: [0.01, 0.01, 0.01] },
      factor_returns: { market: [0.01, 0.01, 0.01] },
      weights: { AAPL: 1000 },
      skipped_symbols: [],
      min_history_length: 35,
    },
    loading: false,
    error: null,
    refresh: vi.fn(),
  }),
}));

const compute = vi.fn().mockResolvedValue({
  ewma_series: [0.1],
  ewma_current: 0.1,
  rolling_series: [0.1],
  garch: { omega: 0.0001, alpha: 0.08, beta: 0.9, persistence: 0.98 },
  garch_forecast: [0.1],
  egarch: { omega: -0.1, alpha: 0.1, gamma: -0.05, beta: 0.95 },
  egarch_forecast: [0.1],
  spike_warning: false,
  spike_message: null,
});

vi.mock("../../hooks/usePredictive", () => ({
  useVolatilityForecast: () => ({
    data: null,
    loading: false,
    error: null,
    compute,
  }),
}));

describe("VolatilityForecastPage", () => {
  it("defaults to My Holdings when an account is available", async () => {
    render(
      <MemoryRouter>
        <VolatilityForecastPage />
      </MemoryRouter>,
    );

    // Holdings is the default mode; paste textarea is hidden until user switches.
    expect(screen.getByRole("button", { name: "My Holdings" })).toHaveClass(/brand/);
    expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
    expect(await screen.findByText("AAPL")).toBeInTheDocument();
  });

  it("runs the forecast against real held-position prices", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <VolatilityForecastPage />
      </MemoryRouter>,
    );

    expect(await screen.findByText("AAPL")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /run forecast/i }));

    expect(compute).toHaveBeenCalledWith({ prices: [100, 101, 102, 103] });
  });

  it("shows paste textarea when switching to Paste Data", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <VolatilityForecastPage />
      </MemoryRouter>,
    );

    await user.click(screen.getByRole("button", { name: "Paste Data" }));
    expect(screen.getByRole("textbox")).toBeInTheDocument();
  });
});
