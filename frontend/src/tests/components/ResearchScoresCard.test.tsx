import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ResearchScoresCard } from "../../components/portfolio/ResearchScoresCard";
import type { ForecastBlock, HorizonModelInfo, HorizonScore, PortfolioDataResponse } from "../../api/types";

function info(horizon: 5 | 21 | 63, edge: boolean): HorizonModelInfo {
  return {
    horizon,
    shipped: edge ? "ridge" : "flat",
    shipped_label: edge ? "Ridge regression (cross-sectional)" : "Baseline A: always flat",
    shipped_is_baseline: !edge,
    measured_edge: edge,
    experimental: !edge,
    edge_margin: 0.02,
    hit_rate: 0.41,
    sign_hit_rate: edge ? 0.561 : 0.5,
    reason: "test",
    test_start: "2019-12",
    test_end: "2026-08",
    months: 81,
    trained_through: "2026-09-30",
    universe_size: 503,
    flat_band: 0.01,
    metrics: [],
  };
}

function scores(excess21: number | null): HorizonScore[] {
  return [5, 21, 63].map((h) => ({
    horizon: h as 5 | 21 | 63,
    expected_excess: h === 21 ? excess21 : 0.004,
    p_up: 0.4,
    p_flat: 0.2,
    p_down: 0.4,
    interval_low: -0.05,
    interval_high: 0.06,
    in_score: true,
    reason: null,
  }));
}

const FORECAST: ForecastBlock = {
  symbol: null,
  as_of: "2026-10-06",
  model_version: "pit-v1-20261006",
  feature_set: "pit-v1",
  features: [],
  benchmark: "SPY",
  horizons: [],
  models: [info(5, true), info(21, false), info(63, false)],
  disclaimer: "Research score. Not a prediction you should trade. Not investment advice.",
  notes: [],
};

let mockData: Partial<PortfolioDataResponse> | null = null;

vi.mock("../../hooks/usePortfolioData", () => ({
  usePortfolioData: () => ({ portfolioData: mockData, loading: false, error: null, refresh: vi.fn() }),
}));

describe("ResearchScoresCard", () => {
  it("asks for an account first", () => {
    mockData = null;
    render(<ResearchScoresCard accountId={null} />);
    expect(screen.getByText(/Select an account above/)).toBeInTheDocument();
    expect(screen.getByText(/Research score\. Not a prediction you should trade/)).toBeInTheDocument();
  });

  it("shows holdings scores, the hit rate, and switches horizon", async () => {
    mockData = {
      forecasts_by_symbol: { AAPL: scores(0.0123), NEWCO: scores(null) },
      forecast: FORECAST,
      weak_share_by_horizon: { "5d": 0.1, "21d": 0.25, "63d": null },
    };
    const user = userEvent.setup();
    render(<ResearchScoresCard accountId={1} />);

    // 21d default: flat shipped, so the no-edge notice shows.
    expect(screen.getByText("+1.23%")).toBeInTheDocument();
    expect(screen.getByText(/No measured edge versus baseline/)).toBeInTheDocument();
    expect(screen.getByText(/25\.0%/)).toBeInTheDocument();
    expect(screen.getByText("Not scored")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "5d" }));
    expect(screen.queryByText(/No measured edge versus baseline/)).not.toBeInTheDocument();
    expect(screen.getByText(/56\.1%/)).toBeInTheDocument();
  });

  it("never offers trade wording", () => {
    mockData = { forecasts_by_symbol: { AAPL: scores(0.02) }, forecast: FORECAST, weak_share_by_horizon: {} };
    const { container } = render(<ResearchScoresCard accountId={1} />);
    expect(container.textContent).not.toMatch(/\b(buy|sell|hold|high conviction)\b/i);
  });
});
