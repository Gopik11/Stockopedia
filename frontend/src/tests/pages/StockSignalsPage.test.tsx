import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { StockSignalsPage } from "../../pages/StockSignalsPage";
import { useAuth } from "../../auth/useAuth";
import type { RankedStock, StockSignalsResponse } from "../../api/types";

vi.mock("../../auth/useAuth");
vi.mock("../../api/hiddenGems", () => ({
  hiddenGemsApi: {
    getLatest: vi.fn().mockResolvedValue({
      hidden_gems: [{ ticker: "NVDA" }],
      scan_date: "2026-09-28",
      matched: 1,
      universe_size: 1,
      finalists: 1,
    }),
  },
}));

function mockRole(role: string, platformRole: string | null = null) {
  vi.mocked(useAuth).mockReturnValue({
    accessToken: "token",
    refreshToken: "refresh",
    currentUser: {
      id: "u1",
      email: "user@example.com",
      is_platform_admin: platformRole !== null,
      platform_role: platformRole,
    },
    org: { id: "o1", name: "Org", slug: "org" },
    entitlements: {
      edition: "enterprise",
      access: true,
      grace: false,
      features: { labs: true },
      plan_code: "enterprise",
      status: "active",
      role,
      seats_used: 1,
      seat_limit: 25,
      accounts_used: 1,
      account_limit: 5,
      entitlements_ver: 1,
    },
    login: vi.fn(),
    register: vi.fn(),
    logout: vi.fn(),
    refreshAccessToken: vi.fn(),
    switchOrg: vi.fn(),
    isAuthenticated: () => true,
  });
}

const ROW: RankedStock = {
  rank: 1,
  ticker: "NVDA",
  company_name: "Nvidia",
  sector: "Information Technology",
  composite_day: 78.2,
  composite_week: 74.5,
  composite_month: 66.0,
  direction_next_day: "Likely Up",
  direction_next_week: "Likely Up",
  direction_next_month: "Neutral / Uncertain",
  financial_score: 8.1,
  trend_score_week: 7.4,
  sector_score: 9.0,
  sentiment_score: 6.2,
  key_reasons: ["ROE 91.9% — top 1% of the universe"],
  assumptions: ["Macro (SPY) headline sentiment unavailable; treated as neutral"],
};

let mockData: StockSignalsResponse | null = null;
const runNowMock = vi.fn();

vi.mock("../../hooks/useStockSignals", () => ({
  useStockSignals: () => ({
    data: mockData,
    loading: false,
    starting: false,
    runActive: false,
    runMessage: null,
    error: null,
    refresh: vi.fn(),
    runNow: runNowMock,
  }),
}));

function response(overrides: Partial<StockSignalsResponse> = {}): StockSignalsResponse {
  return {
    analysis_timestamp: "2026-09-29T22:30:00+00:00",
    subscription_tier: "enterprise",
    selected_stocks: [
      {
        ticker: "NVDA",
        company_name: "Nvidia",
        composite_score: 74.5,
        direction_next_day: "Likely Up",
        direction_next_week: "Likely Up",
        direction_next_month: "Neutral / Uncertain",
        key_reasons: ["ROE 91.9% — top 1% of the universe"],
      },
    ],
    run_date: "2026-09-29",
    universe: "S&P 500",
    universe_as_of: "2026-09-29",
    universe_size: 503,
    engine_version: "stock-signals-v1",
    selection_rule: "5 chosen at random from the top 100 by composite score",
    sentiment_source: "Headline sentiment is scored by an LLM from Yahoo Finance headlines.",
    disclaimer: "Analytical signals only — not investment advice.",
    run_in_progress: false,
    ranked: [ROW],
    ...overrides,
  };
}

function renderPage() {
  return render(
    <MemoryRouter>
      <StockSignalsPage />
    </MemoryRouter>,
  );
}

describe("StockSignalsPage", () => {
  it("renders the selection, ranking, disclaimer, and LLM sentiment label", async () => {
    mockRole("owner");
    mockData = response();
    const user = userEvent.setup();
    renderPage();

    expect(screen.getByText("Today's selection")).toBeInTheDocument();
    expect(screen.getByText(/5 chosen at random from the top 100/)).toBeInTheDocument();
    expect(screen.getByText(/not investment advice/)).toBeInTheDocument();
    expect(screen.getByText(/scored by an LLM/)).toBeInTheDocument();
    expect(screen.getAllByText("NVDA").length).toBeGreaterThan(0);
    // Dual Lab badge when Hidden Gems also lists the ticker
    expect(await screen.findAllByText("Both Labs")).not.toHaveLength(0);

    await user.click(screen.getByRole("button", { name: "Why" }));
    expect(screen.getByText(/treated as neutral/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Open full detail/i })).toHaveAttribute("href", "/stock/NVDA");
  });

  it("shows an empty state before the first run", () => {
    mockRole("owner");
    mockData = response({ ranked: [], selected_stocks: [], run_date: null, universe_size: 0 });
    renderPage();

    expect(screen.getByText(/No scores yet/)).toBeInTheDocument();
  });

  it("shows Run now only to the superadmin, not to tenant owners", async () => {
    mockRole("owner", "superadmin");
    mockData = response();
    const user = userEvent.setup();
    const { unmount } = renderPage();
    await user.click(screen.getByRole("button", { name: "Run now" }));
    expect(runNowMock).toHaveBeenCalled();
    unmount();

    mockRole("owner");
    const { unmount: unmountOwner } = renderPage();
    expect(screen.queryByRole("button", { name: "Run now" })).not.toBeInTheDocument();
    unmountOwner();

    mockRole("owner", "billing_ops");
    renderPage();
    expect(screen.queryByRole("button", { name: "Run now" })).not.toBeInTheDocument();
  });
});
