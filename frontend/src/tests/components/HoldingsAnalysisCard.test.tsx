import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { HoldingsAnalysisCard } from "../../components/ai/HoldingsAnalysisCard";
import { graphsApi, type HoldingsAnalysisResponse } from "../../api/graphs";

vi.mock("../../api/graphs", () => ({
  graphsApi: { holdingsAnalysis: vi.fn() },
}));

function response(overrides: Partial<HoldingsAnalysisResponse> = {}): HoldingsAnalysisResponse {
  return {
    symbol: "UPCO",
    summary: "UPCO: Momentum: Strengthening.",
    badges: [{ label: "Regime: momentum", type: "regime" }],
    volatility_band: "Moderate",
    current_step: "complete",
    regime_details: {
      label: "momentum",
      description: "trending (recent moves have tended to follow through)",
      volatility_ratio: 1.12,
      return_20d_pct: 4.3,
      max_drawdown_20d_pct: -2.1,
      volatility_state: "low-vol",
      kalman_direction: "up",
      sessions_used: 252,
    },
    ...overrides,
  };
}

describe("HoldingsAnalysisCard", () => {
  it("shows the stock's own regime as readable rows, not raw JSON", async () => {
    vi.mocked(graphsApi.holdingsAnalysis).mockResolvedValue(response());
    render(<HoldingsAnalysisCard symbol="UPCO" />);
    fireEvent.click(screen.getByRole("button", { name: "Run Analysis" }));

    expect(await screen.findByText("Own price regime")).toBeInTheDocument();
    expect(screen.getByText("momentum: trending (recent moves have tended to follow through)")).toBeInTheDocument();
    expect(screen.getByText("-2.1%")).toBeInTheDocument();
    expect(screen.getByText("1.12×")).toBeInTheDocument();
    expect(screen.queryByText(/\{"label"/)).not.toBeInTheDocument();
  });

  it("leaves the regime panel out when there isn't enough history", async () => {
    vi.mocked(graphsApi.holdingsAnalysis).mockResolvedValue(response({ regime_details: null, badges: [] }));
    render(<HoldingsAnalysisCard symbol="NEWCO" />);
    fireEvent.click(screen.getByRole("button", { name: "Run Analysis" }));

    expect(await screen.findByText("UPCO: Momentum: Strengthening.")).toBeInTheDocument();
    expect(screen.queryByText("Own price regime")).not.toBeInTheDocument();
  });
});
