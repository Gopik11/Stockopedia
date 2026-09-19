import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { AlphaLeaderboard } from "../../components/performance/AlphaLeaderboard";
import type { AlphaScoreEntry } from "../../api/types";

const rankings: AlphaScoreEntry[] = [
  { asset: "AAPL", alpha_1d: 0.72, alpha_3d: 0.6, alpha_7d: 0.5, alpha_trend: 0.1, tier: "Tier 1 (High Alpha)", sample_size: 12 },
  { asset: "MSFT", alpha_1d: 0.1, alpha_3d: 0.08, alpha_7d: null, alpha_trend: -0.05, tier: "Tier 3 (Low Alpha)", sample_size: 4 },
];

describe("AlphaLeaderboard", () => {
  it("shows an empty message when there are no rankings", () => {
    render(<AlphaLeaderboard rankings={[]} />);
    expect(screen.getByText(/no evaluated signals yet/i)).toBeInTheDocument();
  });

  it("renders one row per asset with its tier badge and alpha scores", () => {
    render(<AlphaLeaderboard rankings={rankings} />);

    expect(screen.getByText("AAPL")).toBeInTheDocument();
    expect(screen.getByText("Tier 1 (High Alpha)")).toBeInTheDocument();
    expect(screen.getByText("0.720")).toBeInTheDocument();

    expect(screen.getByText("MSFT")).toBeInTheDocument();
    expect(screen.getByText("Tier 3 (Low Alpha)")).toBeInTheDocument();
    // A null alpha_7d renders as an em dash rather than crashing.
    expect(screen.getAllByText("—").length).toBeGreaterThan(0);
  });
});
