import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { BenchmarkComparisonPage } from "../../pages/BenchmarkComparisonPage";

vi.mock("../../hooks/usePortfolio", () => ({
  useAccounts: () => ({
    accounts: [{ id: 1, name: "Main", broker: null, base_currency: "USD", created_at: "2026-01-01T00:00:00Z" }],
    loading: false,
    error: null,
    refetch: vi.fn(),
  }),
}));

vi.spyOn(SVGElement.prototype, "getBoundingClientRect").mockReturnValue({
  width: 480,
  height: 140,
  left: 0,
  top: 0,
  right: 480,
  bottom: 140,
  x: 0,
  y: 0,
  toJSON: () => {},
} as DOMRect);

const compareMock = vi.fn().mockResolvedValue({
  account_id: 1,
  benchmark_symbol: "SPY",
  dates: ["2026-01-01", "2026-01-02", "2026-01-03"],
  portfolio_cumulative_returns: [0, 0.05, 0.12],
  benchmark_cumulative_returns: [0, 0.02, 0.04],
  total_portfolio_return: 0.12,
  total_benchmark_return: 0.04,
  excess_return: 0.08,
  beta: 1.4,
  correlation: 0.9,
});

let mockData: unknown = null;

vi.mock("../../hooks/useBenchmark", () => ({
  useBenchmarkComparison: () => ({ data: mockData, loading: false, error: null, compare: compareMock }),
}));

function renderPage() {
  return render(
    <MemoryRouter>
      <BenchmarkComparisonPage />
    </MemoryRouter>,
  );
}

describe("BenchmarkComparisonPage", () => {
  beforeEach(() => {
    mockData = null;
    compareMock.mockClear();
  });

  it("defaults to SPY and lets the user pick QQQ or type a custom symbol", async () => {
    const user = userEvent.setup();
    renderPage();

    const symbolInput = screen.getByDisplayValue("SPY");
    expect(symbolInput).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "QQQ" }));
    expect(screen.getByDisplayValue("QQQ")).toBeInTheDocument();
  });

  it("compares the selected account against the chosen benchmark", async () => {
    const user = userEvent.setup();
    renderPage();

    await user.selectOptions(screen.getByRole("combobox"), "1");
    await user.click(screen.getByRole("button", { name: /^compare$/i }));

    expect(compareMock).toHaveBeenCalledWith(1, "SPY");
  });

  it("renders the chart, stat tiles, and a plain-English summary once results come back", async () => {
    mockData = await compareMock();
    renderPage();

    expect(screen.getByText("Portfolio vs. SPY")).toBeInTheDocument();
    expect(screen.getByText("12.00%")).toBeInTheDocument(); // total portfolio return
    expect(screen.getByText("8.00%")).toBeInTheDocument(); // excess return
    expect(screen.getByText("1.40")).toBeInTheDocument(); // beta
    expect(screen.getByText(/outperformed SPY by 8.00%/)).toBeInTheDocument();
    expect(screen.getByText(/closely tracked/)).toBeInTheDocument();
  });
});
