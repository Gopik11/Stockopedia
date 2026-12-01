import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { HiddenGemsFilters } from "../../api/hiddenGems";
import type { HiddenGem, HiddenGemsFacets, HiddenGemsResponse } from "../../api/types";
import { HiddenGemsPage } from "../../pages/HiddenGemsPage";

vi.mock("../../api/stockSignals", () => ({
  stockSignalsApi: {
    getLatest: vi.fn().mockResolvedValue({
      ranked: [{ ticker: "SEMI1" }],
      run_date: "2026-10-02",
      selected_stocks: [],
    }),
  },
}));

const GEM: HiddenGem = {
  ticker: "SEMI1",
  company_name: "Semi One Inc.",
  exchange: "NASDAQ",
  sector: "Technology",
  industry: "Semiconductors",
  market_cap_category: "small",
  hidden_gem_score: 82.4,
  scores: { F: 8.5, G: 9.0, V: 6.0, M: 7.0, S: 8.0, N: 7.5, I: 7.0, R: 6.0 },
  key_drivers: ["Revenue 3Y CAGR 34.0% — top 6% of scanned stocks"],
  risk_notes: ["Beta 1.80 (high volatility)"],
  rank: 1,
  label: "Strong hidden gem candidate",
  market_cap: 1.2e9,
  company_sentiment: 0.5,
  sentiment_delta: 0.2,
  assumptions: ["Macro (SPY) headline sentiment unavailable; treated as neutral"],
};

const FACETS: HiddenGemsFacets = {
  scan_date: "2026-10-03",
  sectors: [
    { name: "Healthcare", count: 3 },
    { name: "Technology", count: 5 },
  ],
  industries: [{ name: "Semiconductors", count: 2 }],
  market_cap_categories: [{ name: "small", count: 4 }],
};

function response(overrides: Partial<HiddenGemsResponse> = {}): HiddenGemsResponse {
  return {
    scan_timestamp: "2026-10-03T15:10:00+00:00",
    scan_frequency: "weekly",
    universe: "US equities (NYSE + NASDAQ + AMEX)",
    hidden_gems: [GEM],
    scan_date: "2026-10-03",
    engine_version: "hidden-gems-v1",
    universe_size: 3412,
    finalists: 500,
    matched: 1,
    methodology: "Score = 10 x (0.20 F + ...)",
    sentiment_source: "Headline sentiment and event flags are scored by an LLM from Yahoo Finance headlines.",
    disclaimer: "Analytical discovery signals only — not investment advice.",
    run_in_progress: false,
    ...overrides,
  };
}

let mockData: HiddenGemsResponse | null = null;
const seenFilters: HiddenGemsFilters[] = [];

vi.mock("../../hooks/useHiddenGems", () => ({
  useHiddenGems: (filters: HiddenGemsFilters) => {
    seenFilters.push(filters);
    return { data: mockData, facets: FACETS, loading: false, error: null, runActive: false, refresh: vi.fn() };
  },
}));

vi.mock("../../hooks/useLangGraphAccess", () => ({
  useLangGraphAccess: () => ({ enabled: false, research: false }),
}));

function renderPage(url = "/hidden-gems") {
  return render(
    <MemoryRouter initialEntries={[url]}>
      <HiddenGemsPage />
    </MemoryRouter>,
  );
}

describe("HiddenGemsPage", () => {
  beforeEach(() => {
    seenFilters.length = 0;
    mockData = response();
  });

  it("renders candidates, the disclaimer and the LLM sentiment label", async () => {
    const user = userEvent.setup();
    renderPage();

    expect(screen.getByText("SEMI1")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "SEMI1" })).toHaveAttribute("href", "/stock/SEMI1");
    expect(screen.getByText("Strong hidden gem candidate")).toBeInTheDocument();
    expect(screen.getByText(/not investment advice/)).toBeInTheDocument();
    expect(screen.getByText(/scored by an LLM/)).toBeInTheDocument();
    expect(await screen.findByText("Both Labs")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Why" }));
    expect(screen.getByText(/Revenue 3Y CAGR 34.0%/)).toBeInTheDocument();
    expect(screen.getByText("Beta 1.80 (high volatility)")).toBeInTheDocument();
    expect(screen.getByText(/\+0.20 vs last scan/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Open full detail/i })).toHaveAttribute("href", "/stock/SEMI1");
  });

  it("turns filter choices into query filters", async () => {
    const user = userEvent.setup();
    renderPage();

    await user.selectOptions(screen.getByLabelText("Sector"), "Technology");
    await user.selectOptions(screen.getByLabelText("Market cap"), "small");
    await user.click(screen.getByLabelText(/Strong fundamentals/));
    await user.click(screen.getByLabelText(/Moderate risk or safer/));
    await user.click(screen.getByLabelText(/Improving sentiment/));

    expect(seenFilters.at(-1)).toMatchObject({
      sector: "Technology",
      cap: "small",
      min_F: 7,
      min_R: 5,
      improving_sentiment: true,
    });
  });

  it("reads filters from the URL", () => {
    renderPage("/hidden-gems?industry=Semiconductors&min_score=60&sort=V");
    expect(seenFilters.at(-1)).toMatchObject({ industry: "Semiconductors", min_score: 60, sort: "V" });
  });

  it("shows an empty state before the first scan", () => {
    mockData = response({ scan_date: null, hidden_gems: [], matched: 0, universe_size: 0, finalists: 0 });
    renderPage();
    expect(screen.getByText(/No scan yet/)).toBeInTheDocument();
  });
});
