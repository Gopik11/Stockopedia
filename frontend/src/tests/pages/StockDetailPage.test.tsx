import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { StockDetailPage } from "../../pages/StockDetailPage";

function useStatefulMock<TArgs extends unknown[], TResult>(fn: (...args: TArgs) => Promise<TResult>) {
  const [data, setData] = useState<TResult | null>(null);
  const compute = async (...args: TArgs) => {
    const result = await fn(...args);
    setData(result);
    return result;
  };
  return { data, loading: false, error: null, compute };
}

const PRICES = Array.from({ length: 60 }, (_, i) => 100 + i * 0.5);

vi.mock("../../hooks/useMarketData", () => ({
  usePriceHistory: () => ({
    priceHistory: {
      symbol: "AAPL",
      points: PRICES.map((close_price, i) => ({ price_date: `2026-01-${(i % 28) + 1}`, close_price })),
    },
    loading: false,
    error: null,
    refetch: vi.fn(),
  }),
  useFundamentals: () => ({
    fundamentals: {
      symbol: "AAPL",
      market_cap: 4_900_000_000_000,
      trailing_pe: 38.6,
      price_to_book: 52.1,
      trailing_eps: 6.13,
      dividend_yield_pct: 0.32,
      source: "yfinance",
    },
    loading: false,
    error: null,
    refetch: vi.fn(),
  }),
  useNews: () => ({
    news: [
      {
        id: "abc123",
        title: "Apple Announces New Product",
        summary: "A real summary.",
        publisher: "Reuters",
        url: "https://example.com/apple-news",
        published_at: "2026-01-01T00:00:00Z",
      },
    ],
    loading: false,
    error: null,
    refetch: vi.fn(),
  }),
}));

vi.mock("../../hooks/useAi", () => ({
  useCompanySynopsis: () => ({
    data: {
      symbol: "AAPL",
      name: "Apple Inc.",
      synopsis: "Apple designs, manufactures, and sells consumer electronics and software.",
      generated_at: "2026-01-01T00:00:00Z",
    },
    loading: false,
    error: null,
    refetch: vi.fn(),
  }),
}));

vi.mock("../../hooks/usePortfolio", () => ({
  usePositionsSummary: () => ({
    summary: {
      invested_value: 1000,
      current_value: 1100,
      unrealized_pnl: 100,
      unrealized_pnl_pct: 0.1,
      day_pnl: 10,
      day_pnl_pct: 0.01,
      positions: [
        {
          id: 1,
          symbol: "AAPL",
          name: "Apple Inc.",
          quantity: 10,
          avg_cost: 100,
          invested_value: 1000,
          has_price_data: true,
          last_price: 129.5,
          previous_close: 129.0,
          price_as_of: "2026-02-28",
          current_value: 1295,
          unrealized_pnl: 295,
          unrealized_pnl_pct: 0.295,
          day_change_pct: 0.00388,
          day_pnl: 5,
        },
      ],
    },
    loading: false,
    error: null,
    refetch: vi.fn(),
  }),
  useCreateTrade: () => ({ submit: submitMock, submitting: false, error: null }),
}));

const submitMock = vi.fn().mockResolvedValue({ id: 1 });

const computeVolatility = vi.fn().mockResolvedValue({ volatility: 0.22, annualized: true });
const computeDrawdown = vi.fn().mockResolvedValue({
  max_drawdown: -0.08,
  drawdown_series: [],
  peak_index: 0,
  trough_index: 1,
});

vi.mock("../../hooks/useAnalytics", () => ({
  useVolatility: () => useStatefulMock(computeVolatility),
  useDrawdown: () => useStatefulMock(computeDrawdown),
}));

const computeForecast = vi.fn().mockResolvedValue({
  ewma_series: [0.2],
  ewma_current: 0.2,
  rolling_series: Array.from({ length: 40 }, () => 0.2),
  garch: { omega: 0.0001, alpha: 0.08, beta: 0.9, persistence: 0.98 },
  garch_forecast: [0.2],
  egarch: { omega: -0.1, alpha: 0.1, gamma: -0.05, beta: 0.95 },
  egarch_forecast: [0.2],
  spike_warning: false,
  spike_message: null,
});
const computeRegime = vi.fn().mockResolvedValue({
  current_regime: {
    label: "risk-on",
    volatility: 0.2,
    volatility_ratio: 1,
    trend: 0.01,
    cumulative_return: 0.1,
    drawdown: -0.05,
    autocorrelation: 0,
  },
  regime_history: [],
  markov_switching: { current_state: "low-vol", state_series: [], transition_matrix: [], persistence: {} },
  kalman_trend: {
    level: [100, 101, 102],
    trend: [0.01],
    direction: "up",
    current_level: 129,
    current_trend: 0.01,
  },
});
const computeML = vi.fn().mockResolvedValue({
  model_type: "gradient_boosting",
  probability_up: 0.62,
  probability_down: 0.38,
  train_accuracy: 0.7,
  feature_importances: { momentum_short: 0.4, volatility_short: 0.3 },
  short_term_volatility_forecast: 0.2,
  anomaly_detected: false,
  num_anomalies_in_history: 0,
  anomaly_indices: [],
});

vi.mock("../../hooks/usePredictive", () => ({
  useVolatilityForecast: () => useStatefulMock(computeForecast),
  useRegimeDetection: () => useStatefulMock(computeRegime),
  useMLSignals: () => useStatefulMock(computeML),
}));

const runBacktest = vi.fn().mockResolvedValue(undefined);
vi.mock("../../hooks/useBacktest", () => ({
  useBacktest: () => ({
    results: [
      {
        symbol: "AAPL",
        model_type: "gradient_boosting",
        sample_size: 200,
        date_range_start: "2025-06-01",
        date_range_end: "2026-01-01",
        hit_rate: 0.53,
        precision: 0.5,
        recall: 0.5,
        baseline_always_up_hit_rate: 0.5,
        baseline_random_hit_rate: 0.5,
        beats_always_up_baseline: true,
        beats_random_baseline: true,
        mean_daily_strategy_return: 0.001,
        mean_daily_buy_and_hold_return: 0.0008,
        mean_daily_strategy_return_net_of_costs: 0.0007,
        num_trades: 42,
        fee_bps: 5.0,
        slippage_bps: 2.0,
        reason: null,
        created_at: "2026-01-01T00:00:00Z",
      },
    ],
    loading: false,
    runningBacktest: false,
    error: null,
    runBacktest,
    refresh: vi.fn(),
  }),
}));

vi.mock("../../hooks/useLangGraphAccess", () => ({
  useLangGraphAccess: () => ({ enabled: false, research: false }),
}));

function renderPage() {
  return render(
    <MemoryRouter initialEntries={["/stock/AAPL?accountId=1"]}>
      <Routes>
        <Route path="/stock/:symbol" element={<StockDetailPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("StockDetailPage", () => {
  it("renders the header, position summary, company overview, and news on Overview", () => {
    renderPage();

    expect(screen.getByRole("heading", { name: "AAPL" })).toBeInTheDocument();
    expect(screen.getByText("Apple Inc.")).toBeInTheDocument();
    expect(screen.getByText("Your Position")).toBeInTheDocument();
    expect(
      screen.getByText("Apple designs, manufactures, and sells consumer electronics and software."),
    ).toBeInTheDocument();
    expect(screen.getByText("Apple Announces New Product")).toBeInTheDocument();
    expect(screen.getByText(/Reuters/)).toBeInTheDocument();
  });

  it("shows price history and total return on the Historical tab", async () => {
    const user = userEvent.setup();
    renderPage();

    await user.click(screen.getByRole("button", { name: "Historical" }));
    expect(screen.getByText(/return$/i)).toBeInTheDocument();
    expect(screen.getByText("60")).toBeInTheDocument();
    expect(screen.getByText("Latest history date")).toBeInTheDocument();
    expect(screen.getByText("First-to-last close in selected range")).toBeInTheDocument();
  });

  it("shows fundamentals on the Financials tab", async () => {
    const user = userEvent.setup();
    renderPage();

    await user.click(screen.getByRole("button", { name: "Financials" }));
    // Richer FinancialsPanel uses section cards (Valuation, etc.)
    expect(screen.getByText("Valuation")).toBeInTheDocument();
    expect(screen.getByText("Trailing P/E")).toBeInTheDocument();
    expect(screen.getAllByText("38.6").length).toBeGreaterThanOrEqual(1);
  });

  it("runs outlook analysis and renders regime and accuracy panels", async () => {
    const user = userEvent.setup();
    renderPage();

    await user.click(screen.getByRole("button", { name: "Outlook" }));
    await user.click(screen.getByRole("button", { name: /generate outlook/i }));

    expect(computeVolatility).toHaveBeenCalledWith(PRICES);
    expect(computeForecast).toHaveBeenCalledWith({ prices: PRICES });
    expect(computeRegime).toHaveBeenCalledWith({ prices: PRICES });
    expect(computeML).toHaveBeenCalledWith({ prices: PRICES });

    expect(await screen.findByText(/risk-on/i)).toBeInTheDocument();
    expect(screen.getByText(/GARCH persistence/i)).toBeInTheDocument();
    expect(screen.getByText("53.00%")).toBeInTheDocument();
    expect(screen.getAllByText("Yes").length).toBeGreaterThanOrEqual(2);
  });

  it("opens a prefilled Buy modal and submits against the account id from the URL", async () => {
    const user = userEvent.setup();
    renderPage();

    await user.click(screen.getByRole("button", { name: "Buy" }));
    const dialog = await screen.findByRole("dialog", { name: /buy aapl/i });
    const withinDialog = within(dialog);

    await user.type(withinDialog.getByPlaceholderText("Quantity"), "3");
    await user.type(withinDialog.getByPlaceholderText("Price"), "130");
    await user.click(withinDialog.getByRole("button", { name: /record trade/i }));

    await waitFor(() =>
      expect(submitMock).toHaveBeenCalledWith(
        expect.objectContaining({
          account_id: 1,
          symbol: "AAPL",
          trade_type: "BUY",
          quantity: 3,
          price: 130,
        }),
      ),
    );
  });
});
