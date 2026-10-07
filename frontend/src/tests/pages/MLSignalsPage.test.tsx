import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MLSignalsPage } from "../../pages/MLSignalsPage";
import { useAuth } from "../../auth/useAuth";
import type { MLSignalInput } from "../../api/predictive";
import type { HorizonModelInfo, MLSignalResponse } from "../../api/types";

vi.mock("../../auth/useAuth");
vi.mock("../../hooks/usePortfolio", () => ({ useAccounts: () => ({ accounts: [] }) }));
vi.mock("../../hooks/usePortfolioData", () => ({ usePortfolioData: () => ({ portfolioData: null }) }));

function metrics(signHit: number) {
  return ["flat", "momentum", "ridge", "hgb"].map((model) => ({
    model,
    label: model,
    is_baseline: model === "flat" || model === "momentum",
    shipped: model === "momentum",
    mae: 0.05,
    hit_rate: 0.4,
    sign_hit_rate: model === "flat" ? 0.5 : signHit,
    long_short_net_mean: model === "flat" ? null : 0.001,
    long_only_net_mean: model === "flat" ? null : 0.002,
    n_test: 1000,
  }));
}

function info(horizon: 5 | 21 | 63, edge: boolean): HorizonModelInfo {
  return {
    horizon,
    shipped: "momentum",
    shipped_label: "Baseline B: sign of 12-1 momentum",
    shipped_is_baseline: true,
    measured_edge: edge,
    experimental: !edge,
    edge_margin: 0.02,
    hit_rate: 0.4,
    sign_hit_rate: edge ? 0.545 : 0.51,
    reason: "test",
    test_start: "2019-12",
    test_end: "2026-08",
    months: 81,
    trained_through: "2026-09-30",
    universe_size: 503,
    flat_band: 0.01,
    metrics: metrics(edge ? 0.545 : 0.51),
  };
}

const RESPONSE: MLSignalResponse = {
  model_type: null,
  probability_up: null,
  probability_down: null,
  train_accuracy: null,
  feature_importances: null,
  short_term_volatility_forecast: null,
  anomaly_detected: null,
  num_anomalies_in_history: null,
  anomaly_indices: null,
  legacy_unvalidated: false,
  forecast: {
    symbol: "AAPL",
    as_of: "2026-10-06",
    model_version: "pit-v1-20261006",
    feature_set: "pit-v1",
    features: ["12-1 month momentum"],
    benchmark: "SPY",
    horizons: [5, 21, 63].map((h) => ({
      horizon: h as 5 | 21 | 63,
      expected_excess: h / 1000,
      p_up: 0.4,
      p_flat: 0.2,
      p_down: 0.4,
      interval_low: -0.05,
      interval_high: 0.05,
      in_score: true,
      reason: null,
    })),
    models: [info(5, false), info(21, true), info(63, false)],
    disclaimer: "Research score. Not a prediction you should trade. Not investment advice.",
    notes: ["Universe: today's S&P 500 constituents plus held symbols, so history has survivorship bias."],
  },
  universe: [
    { rank: 1, symbol: "NVDA", horizon: 21, expected_excess: 0.03, p_up: 0.5, p_flat: 0.2, p_down: 0.3, interval_low: -0.04, interval_high: 0.1, in_score: true, reason: null },
  ],
};

const calls: MLSignalInput[] = [];
vi.mock("../../hooks/usePredictive", () => ({
  useMLSignals: () => ({
    data: calls.length ? RESPONSE : null,
    loading: false,
    error: null,
    compute: async (input: MLSignalInput) => {
      calls.push(input);
      return RESPONSE;
    },
  }),
}));

function mockLabs(labs: boolean) {
  vi.mocked(useAuth).mockReturnValue({
    entitlements: { features: { labs } },
  } as unknown as ReturnType<typeof useAuth>);
}

function renderPage() {
  return render(
    <MemoryRouter>
      <MLSignalsPage />
    </MemoryRouter>,
  );
}

describe("MLSignalsPage", () => {
  beforeEach(() => {
    calls.length = 0;
  });

  it("requests the stored score with horizon and universe, never refitting", async () => {
    mockLabs(true);
    const user = userEvent.setup();
    renderPage();
    expect(screen.getByText("Research score. Not a prediction you should trade. Not investment advice.")).toBeInTheDocument();

    await user.type(screen.getByLabelText("Symbol"), "aapl");
    await user.click(screen.getByRole("button", { name: "Show score and universe" }));
    expect(calls[0]).toEqual({ symbol: "AAPL", horizon: 21, universe: true });
    expect(calls[0].prices).toBeUndefined();
  });

  it("shows hit rate, baselines and the no-edge notice by horizon", async () => {
    mockLabs(true);
    calls.push({ symbol: "AAPL" });
    const user = userEvent.setup();
    renderPage();

    // 21d: momentum ships with a measured edge over a coin flip.
    expect(screen.getAllByText(/54\.5%/).length).toBeGreaterThan(0);
    expect(screen.queryByText(/No measured edge versus baseline/)).not.toBeInTheDocument();
    expect(screen.getByText("50% (by construction)")).toBeInTheDocument();
    expect(screen.getByText(/survivorship bias/)).toBeInTheDocument();
    expect(screen.getByText("NVDA")).toBeInTheDocument();
    expect(screen.getByText(/not in the score/)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "5d" }));
    expect(screen.getByText(/No measured edge versus baseline/)).toBeInTheDocument();
  });

  it("Lite-style access asks for the score only, without the universe", async () => {
    mockLabs(false);
    const user = userEvent.setup();
    renderPage();
    await user.type(screen.getByLabelText("Symbol"), "msft");
    await user.click(screen.getByRole("button", { name: "Show score" }));
    expect(calls[0]).toEqual({ symbol: "MSFT", horizon: 21, universe: undefined });
  });

  it("labels the legacy model as unvalidated and adds no trade wording to the research view", () => {
    mockLabs(true);
    calls.push({ symbol: "AAPL" });
    const { container } = renderPage();
    expect(screen.getByText(/Legacy per-request model \(unvalidated\)/)).toBeInTheDocument();
    expect(container.textContent).not.toMatch(/\b(buy|sell|hold|high conviction|will go up)\b/i);
  });
});
