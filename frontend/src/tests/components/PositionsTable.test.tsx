import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import type { ReactElement } from "react";
import { describe, expect, it, vi } from "vitest";
import { PositionsTable } from "../../components/portfolio/PositionsTable";
import type { PositionMarketData } from "../../api/types";

function renderWithRouter(ui: ReactElement) {
  return render(<MemoryRouter>{ui}</MemoryRouter>);
}

const position: PositionMarketData = {
  id: 1,
  symbol: "AAPL",
  name: "Apple Inc.",
  quantity: 10,
  avg_cost: 150,
  invested_value: 1500,
  has_price_data: true,
  last_price: 165,
  previous_close: 160,
  price_as_of: "2026-01-05",
  current_value: 1650,
  unrealized_pnl: 150,
  unrealized_pnl_pct: 0.1,
  day_change_pct: 0.03125,
  day_pnl: 50,
};

const positionWithoutPriceData: PositionMarketData = {
  ...position,
  id: 2,
  symbol: "ZZZZ",
  name: "ZZZZ",
  has_price_data: false,
  last_price: null,
  previous_close: null,
  price_as_of: null,
  current_value: 1500,
  unrealized_pnl: null,
  unrealized_pnl_pct: null,
  day_change_pct: null,
  day_pnl: null,
};

describe("PositionsTable", () => {
  it("shows an empty message when there are no positions", () => {
    renderWithRouter(<PositionsTable positions={[]} />);
    expect(screen.getByText(/no open positions/i)).toBeInTheDocument();
  });

  it("renders a row per position with real LTP and P&L", () => {
    renderWithRouter(<PositionsTable positions={[position]} />);
    expect(screen.getByText("AAPL")).toBeInTheDocument();
    expect(screen.getByText("Apple Inc.")).toBeInTheDocument();
    // Avg cost and P&L both show $150.00
    expect(screen.getAllByText(/\$?150\.00/).length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText(/\$?165\.00/)).toBeInTheDocument();
    expect(screen.getByText(/1,650/)).toBeInTheDocument();
    expect(screen.getByText(/10\.00%/)).toBeInTheDocument();
  });

  it("labels a position with no ingested price data instead of showing a bare dash for LTP", () => {
    renderWithRouter(<PositionsTable positions={[positionWithoutPriceData]} />);
    expect(screen.getByText("No price data")).toBeInTheDocument();
    expect(screen.getAllByText("—").length).toBeGreaterThanOrEqual(1);
  });

  it("shows the end-of-day date alongside LTP, not a bare number", () => {
    renderWithRouter(<PositionsTable positions={[position]} />);
    expect(screen.getByText(/EOD/)).toBeInTheDocument();
  });

  it("calls onQuickTrade with the right symbol and side when Buy/Sell is clicked", async () => {
    const user = userEvent.setup();
    const onQuickTrade = vi.fn();
    renderWithRouter(<PositionsTable positions={[position]} onQuickTrade={onQuickTrade} />);

    await user.click(screen.getByRole("button", { name: "Buy" }));
    expect(onQuickTrade).toHaveBeenCalledWith("AAPL", "BUY");

    await user.click(screen.getByRole("button", { name: "Sell" }));
    expect(onQuickTrade).toHaveBeenCalledWith("AAPL", "SELL");
  });

  it("links the symbol to its detail page, carrying the account id along", () => {
    renderWithRouter(<PositionsTable positions={[position]} accountId={7} />);
    expect(screen.getByRole("link", { name: "AAPL" })).toHaveAttribute("href", "/stock/AAPL?accountId=7");
  });
});
