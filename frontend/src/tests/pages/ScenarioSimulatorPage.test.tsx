import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { ScenarioSimulatorPage } from "../../pages/ScenarioSimulatorPage";

vi.mock("../../hooks/usePortfolio", () => ({
  useAccounts: () => ({
    accounts: [{ id: 1, name: "Main", broker: null, base_currency: "USD", created_at: "2026-01-01T00:00:00Z" }],
    loading: false,
    error: null,
    refetch: vi.fn(),
  }),
  usePositions: () => ({
    positions: [
      {
        id: 1,
        instrument: { symbol: "AAPL", name: "Apple Inc.", sector: "Technology" },
        quantity: 10,
        avg_cost: 100,
      },
    ],
    loading: false,
    error: null,
    refetch: vi.fn(),
  }),
}));

const REAL_RETURNS_BY_SYMBOL = { AAPL: [0.01, -0.01, 0.02], MSFT: [0.005, 0.01, -0.005] };
const REAL_WEIGHTS = { AAPL: 1000, MSFT: 2000 };
const REAL_SECTOR_BY_SYMBOL = { AAPL: "Technology", MSFT: "Technology" };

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
      sector_by_symbol: REAL_SECTOR_BY_SYMBOL,
    },
    loading: false,
    error: null,
    refresh: vi.fn(),
  }),
}));

const macroCompute = vi.fn().mockResolvedValue({
  correlation_forecasts: [],
  stress_propagation: { shock_symbol: "__MARKET__", shock_pct: -0.1, position_impacts: {}, portfolio_impact_pct: -0.05 },
});
const sectorCompute = vi.fn().mockResolvedValue({
  shock_sector: "Technology",
  shock_pct: -0.1,
  position_impacts: {},
  sector_impacts: {},
  portfolio_impact_pct: -0.04,
});

vi.mock("../../hooks/usePredictive", () => ({
  useStressForecast: () => ({ data: null, loading: false, error: null, compute: macroCompute }),
  useSectorRotationForecast: () => ({ data: null, loading: false, error: null, compute: sectorCompute }),
}));

function renderPage() {
  return render(
    <MemoryRouter>
      <ScenarioSimulatorPage />
    </MemoryRouter>,
  );
}

describe("ScenarioSimulatorPage", () => {
  it("renders the uniform shock slider and per-position impact table", () => {
    renderPage();

    expect(screen.getByText("Uniform Shock")).toBeInTheDocument();
    expect(screen.getByText("-10% shock")).toBeInTheDocument();
    expect(screen.getByText("AAPL")).toBeInTheDocument();
  });

  it("runs a macro shock against the real market factor once an account is selected", async () => {
    const user = userEvent.setup();
    renderPage();

    await user.selectOptions(screen.getByRole("combobox"), "1");
    await user.click(screen.getByRole("button", { name: /run macro shock/i }));

    expect(macroCompute).toHaveBeenCalledWith({
      returns_by_symbol: { ...REAL_RETURNS_BY_SYMBOL, __MARKET__: [0.0075, 0.0, 0.0075] },
      weights: REAL_WEIGHTS,
      shock_symbol: "__MARKET__",
      shock_pct: -0.1,
    });
  });

  it("runs a sector rotation shock with the real classified sector for held symbols", async () => {
    const user = userEvent.setup();
    renderPage();

    await user.selectOptions(screen.getByRole("combobox"), "1");
    await user.click(screen.getByRole("button", { name: /run sector rotation/i }));

    expect(sectorCompute).toHaveBeenCalledWith({
      returns_by_symbol: REAL_RETURNS_BY_SYMBOL,
      weights: REAL_WEIGHTS,
      sector_by_symbol: REAL_SECTOR_BY_SYMBOL,
      shock_sector: "Technology",
      shock_pct: -0.1,
    });
  });
});
