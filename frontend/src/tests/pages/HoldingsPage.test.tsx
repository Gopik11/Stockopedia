import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { HoldingsPage } from "../../pages/HoldingsPage";
import { useAuth } from "../../auth/useAuth";

vi.mock("../../auth/useAuth");

vi.mocked(useAuth).mockReturnValue({
  accessToken: "token",
  refreshToken: "refresh",
  currentUser: { id: "u1", email: "user@example.com" },
  org: { id: "o1", name: "Org", slug: "org" },
  entitlements: {
    edition: "mini",
    access: true,
    grace: false,
    features: {},
    plan_code: "mini",
    status: "trialing",
    role: "owner",
    seats_used: 1,
    seat_limit: 3,
    accounts_used: 1,
    account_limit: 1,
    entitlements_ver: 1,
  },
  login: vi.fn(),
  register: vi.fn(),
  logout: vi.fn(),
  refreshAccessToken: vi.fn(),
  switchOrg: vi.fn(),
  isAuthenticated: () => true,
});

const AAPL_POSITION = {
  id: 1,
  symbol: "AAPL",
  name: "Apple Inc.",
  quantity: 10,
  avg_cost: 100,
  invested_value: 1000,
  has_price_data: true,
  last_price: 110,
  previous_close: 108,
  price_as_of: "2026-01-05",
  current_value: 1100,
  unrealized_pnl: 100,
  unrealized_pnl_pct: 0.1,
  day_change_pct: 0.0185,
  day_pnl: 10,
};

let mockPositions: unknown[] = [AAPL_POSITION];

vi.mock("../../hooks/usePortfolio", () => ({
  useAccounts: () => ({
    accounts: [{ id: 1, name: "Main", broker: null, base_currency: "USD", created_at: "2026-01-01T00:00:00Z" }],
    loading: false,
    error: null,
    refetch: vi.fn(),
  }),
  usePositionsSummary: () => ({
    summary: {
      invested_value: 1000,
      current_value: 1100,
      unrealized_pnl: 100,
      unrealized_pnl_pct: 0.1,
      day_pnl: 10,
      day_pnl_pct: 0.01,
      positions: mockPositions,
    },
    loading: false,
    error: null,
    refetch: refetchSummaryMock,
  }),
  useCreateTrade: () => ({ submit: submitMock, submitting: false, error: null }),
  useUpdateTrade: () => ({ submit: updateTradeMock, submitting: false, error: null }),
  useDeleteTrade: () => ({ submit: deleteTradeMock, submitting: false, error: null }),
  useCreateAccount: () => ({ submit: vi.fn(), submitting: false, error: null }),
  useUpdateAccount: () => ({ submit: vi.fn(), submitting: false, error: null }),
  useDeleteAccount: () => ({ submit: vi.fn(), submitting: false, error: null }),
  useCsvIngest: () => ({ upload: vi.fn(), submitting: false, error: null }),
  usePortfolioSignals: () => ({
    signals: {
      as_of: "2026-11-21",
      market_regime: { benchmark: "S&P 500 (SPY)", state: "Risk-on", risk_on: true, detail: "S&P 500 (SPY): above its 200-day average" },
      recommendations_enabled: true,
      disclaimer: "Rule-based signal; not personalised investment advice.",
      positions: [
        {
          symbol: "AAPL", name: "Apple", weight_pct: 60, drawdown_pct: -3, sessions: 260,
          momentum: { state: "Strengthening", detail: "Price 120 vs 20-day avg 115" },
          volatility: { band: "Moderate", annualized_pct: 22.5, detail: "Annualized volatility 22.5%" },
          trend: { state: "Above 200-day average", above: true, detail: "Price vs 200-day +8%" },
          range: { atr: 2.4, atr_pct: 2, low_1d: 117.6, high_1d: 122.4, low_5d: 114.6, high_5d: 125.4, support_20d: 110, resistance_20d: 123, estimated: false, detail: "Typical daily move 2.4" },
          valuation: { state: "Above portfolio median", pe: 30, relative_pct: 25, detail: "Trailing P/E 30 vs portfolio median 24" },
          recommendation: { label: "Buy", score: 3.5, confidence: "normal", reasons: ["Momentum strengthening (+2)"], disclaimer: "Not advice" },
        },
      ],
      attention: [],
    },
    loading: false,
    error: null,
    refetch: vi.fn(),
  }),
  useTrades: () => ({
    trades: [
      {
        id: 7, account_id: 1, trade_type: "BUY", quantity: 10, price: 100, fee: 0,
        trade_date: "2026-03-15T00:00:00Z", broker: "Zerodha", created_at: "2026-03-15T00:00:00Z",
        instrument: {
          id: 1, symbol: "AAPL", name: "Apple Inc.", asset_class: null, sector: "Technology",
          currency: "USD", exchange: "NASDAQ",
        },
      },
    ],
    loading: false,
    error: null,
    refetch: vi.fn(),
  }),
}));

const submitMock = vi.fn().mockResolvedValue({ id: 1 });
const updateTradeMock = vi.fn().mockResolvedValue({ id: 7 });
const deleteTradeMock = vi.fn().mockResolvedValue(undefined);
const refetchSummaryMock = vi.fn();
const runIngestionMock = vi.fn().mockResolvedValue(undefined);

vi.mock("../../hooks/useLiveData", () => ({
  useLiveData: () => ({
    tickers: [],
    loading: false,
    runningIngestion: false,
    error: null,
    runIngestion: runIngestionMock,
    refresh: vi.fn(),
    results: [{ symbol: "BADSYM", rows_fetched: 0, attempts: 3, error: "timeout fetching BADSYM" }],
  }),
}));

vi.mock("../../hooks/useTax", () => ({
  useRealizedSummary: () => ({
    summary: {
      year: 2026, year_label: "2026", short_term_label: "Short-term", long_term_label: "Long-term",
      total: 1250.5, short_term: 1000.5, long_term: 250, proceeds: 0, cost_basis: 0, by_symbol: [], by_account: [],
    },
    loading: false, error: null, refetch: vi.fn(),
  }),
}));

function renderPage() {
  return render(
    <MemoryRouter>
      <HoldingsPage />
    </MemoryRouter>,
  );
}

describe("HoldingsPage", () => {
  afterEach(() => {
    mockPositions = [AAPL_POSITION];
  });

  it("opens a prefilled Buy/Sell modal from a position row and submits the trade", async () => {
    const user = userEvent.setup();
    renderPage();

    await user.click(screen.getByRole("button", { name: "Sell" }));

    const dialog = await screen.findByRole("dialog", { name: /sell aapl/i });
    const withinDialog = within(dialog);

    await user.type(withinDialog.getByPlaceholderText("Quantity"), "5");
    await user.type(withinDialog.getByPlaceholderText("Price"), "120");
    await user.click(withinDialog.getByRole("button", { name: /record trade/i }));

    await waitFor(() =>
      expect(submitMock).toHaveBeenCalledWith(
        expect.objectContaining({ account_id: 1, symbol: "AAPL", trade_type: "SELL", quantity: 5, price: 120 }),
      ),
    );
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  });

  it("shows market data coverage and the latest available position price date", () => {
    renderPage();

    expect(screen.getByRole("heading", { name: "Market data coverage" })).toBeInTheDocument();
    expect(screen.getByText("Priced positions")).toBeInTheDocument();
    expect(screen.getByText("Latest position price")).toBeInTheDocument();
    expect(screen.getByText(new Date("2026-01-05T00:00:00").toLocaleDateString())).toBeInTheDocument();
    expect(screen.getByRole("progressbar", { name: "Portfolio price coverage" })).toHaveAttribute("aria-valuenow", "100");
  });

  it("does not show the fetch-price-history banner when every position has real price data", () => {
    renderPage();

    expect(screen.queryByRole("button", { name: /fetch price history/i })).not.toBeInTheDocument();
  });

  it("offers to fetch price history for positions missing it, and refreshes on success", async () => {
    mockPositions = [AAPL_POSITION, { ...AAPL_POSITION, id: 2, symbol: "AMZN", has_price_data: false, last_price: null }];
    const user = userEvent.setup();
    renderPage();

    expect(screen.getByText(/1 position showing "No price data"/)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /fetch price history/i }));

    await waitFor(() => expect(runIngestionMock).toHaveBeenCalledWith(expect.objectContaining({ only_missing: true })));
    expect(refetchSummaryMock).toHaveBeenCalled();
  });
});

describe("HoldingsPage transactions", () => {
  it("lists recorded trades with company, sector, exchange, broker and account", () => {
    render(
      <MemoryRouter>
        <HoldingsPage />
      </MemoryRouter>,
    );
    const row = screen.getByText("Zerodha").closest("tr")!;
    expect(row.textContent).toContain("2026-03-15");
    expect(row.textContent).toContain("Apple Inc.");
    expect(row.textContent).toContain("Technology");
    expect(row.textContent).toContain("NASDAQ");
    expect(row.textContent).toContain("Main");
  });

  it("exposes Edit and Delete actions on each trade row", () => {
    render(
      <MemoryRouter>
        <HoldingsPage />
      </MemoryRouter>,
    );
    expect(screen.getByRole("button", { name: "Edit" })).toBeInTheDocument();
    // Trade row Delete (exact); account action is "Delete account"
    expect(screen.getByRole("button", { name: /^Delete$/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Delete account/i })).toBeInTheDocument();
  });
});

describe("HoldingsPage realized P&L and fetch failures", () => {
  it("shows realized P&L for the tax year and lists symbols whose prices failed", () => {
    render(
      <MemoryRouter>
        <HoldingsPage />
      </MemoryRouter>,
    );
    expect(screen.getByText(/Realised P&L · 2026/)).toBeInTheDocument();
    // formatMoney: +$1,250.50
    expect(screen.getByText(/\+\$?1,250\.50/)).toBeInTheDocument();
    expect(screen.getByText(/BADSYM — timeout fetching BADSYM \(tried 3×\)/)).toBeInTheDocument();
  });
});

describe("HoldingsPage signals", () => {
  it("shows scannable badges, the expected range and the disclaimer", () => {
    render(
      <MemoryRouter>
        <HoldingsPage />
      </MemoryRouter>,
    );
    expect(screen.getByText("Strengthening")).toHaveAttribute("title", "Price 120 vs 20-day avg 115");
    expect(screen.getByText("Moderate")).toBeInTheDocument();
    expect(screen.getByText("Above 200d")).toBeInTheDocument();
    expect(screen.getByText("P/E above portfolio median")).toBeInTheDocument();
    expect(screen.getAllByText("Buy").some((el) => el.getAttribute("title")?.includes("Momentum strengthening"))).toBe(true);
    expect(screen.getByText(/117.6–122.4/)).toBeInTheDocument();
    expect(screen.getByText(/not personalised investment advice/)).toBeInTheDocument();
  });
});
