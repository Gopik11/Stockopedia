import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { DashboardPage } from "../../pages/DashboardPage";
import { useLangGraphAccess } from "../../hooks/useLangGraphAccess";
import type { PositionMarketData } from "../../api/types";

function position(symbol: string, quantity: number, current_value: number): PositionMarketData {
  return {
    id: symbol.length,
    symbol,
    name: symbol,
    quantity,
    avg_cost: 10,
    invested_value: 10 * quantity,
    has_price_data: true,
    last_price: quantity ? current_value / quantity : 12,
    previous_close: null,
    price_as_of: "2026-11-20",
    current_value,
    unrealized_pnl: 0,
    unrealized_pnl_pct: 0,
    day_change: null,
    day_change_pct: null,
    day_pnl: null,
  } as PositionMarketData;
}

const POSITIONS = [
  position("SMALL", 1, 100),
  position("BIG", 10, 5000),
  position("SOLD", 0, 0), // fully sold: no chip
  position("MID", 5, 1200),
];

vi.mock("../../hooks/usePortfolio", () => ({
  useAccounts: () => ({ accounts: [], loading: false, error: null, refetch: vi.fn() }),
  usePositionsSummary: () => ({
    summary: { invested_value: 0, current_value: 6300, unrealized_pnl: 0, unrealized_pnl_pct: 0, day_pnl: 0, day_pnl_pct: 0, positions: POSITIONS, as_of: null },
    loading: false,
    error: null,
    refetch: vi.fn(),
  }),
  usePortfolioSignals: () => ({ signals: null, loading: false, error: null, refetch: vi.fn() }),
}));
vi.mock("../../hooks/useTax", () => ({ useRealizedSummary: () => ({ summary: null }) }));
vi.mock("../../hooks/useLangGraphAccess", () => ({ useLangGraphAccess: vi.fn() }));
vi.mock("../../components/portfolio/PositionsTable", () => ({ PositionsTable: () => null }));
vi.mock("../../api/graphs", () => ({ graphsApi: { holdingsAnalysis: vi.fn(), weeklyReport: vi.fn() } }));

function renderDashboard(access: { enabled: boolean; research: boolean }) {
  vi.mocked(useLangGraphAccess).mockReturnValue(access);
  render(
    <MemoryRouter>
      <DashboardPage />
    </MemoryRouter>,
  );
}

describe("DashboardPage LangGraph sections", () => {
  beforeEach(() => vi.mocked(useLangGraphAccess).mockReset());

  it("shows neither card where the deployment hasn't enabled LangGraph", () => {
    renderDashboard({ enabled: false, research: false });
    expect(screen.queryByText("Focus analysis")).not.toBeInTheDocument();
    expect(screen.queryByText(/weekly report/i)).not.toBeInTheDocument();
  });

  it("shows only the weekly report without research access (e.g. India)", () => {
    renderDashboard({ enabled: true, research: false });
    expect(screen.getAllByText(/weekly report/i).length).toBeGreaterThan(0);
    expect(screen.queryByText("Focus analysis")).not.toBeInTheDocument();
  });

  it("offers the largest open holdings as one-click focus symbols", () => {
    renderDashboard({ enabled: true, research: true });
    expect(screen.getByText("Focus analysis")).toBeInTheDocument();
    const chips = screen.getAllByRole("button", { pressed: false }).map((b) => b.textContent);
    expect(chips).toEqual(["BIG", "MID", "SMALL"]); // by value, sold position left out

    fireEvent.click(screen.getByRole("button", { name: "BIG" }));
    expect(screen.getByRole("button", { name: "BIG" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Run Analysis" })).toBeInTheDocument();
  });
});
