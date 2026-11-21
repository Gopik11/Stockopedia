import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { AttentionList } from "../../components/portfolio/AttentionList";
import { SignalBadges } from "../../components/portfolio/SignalBadges";
import type { PortfolioSignalsResponse } from "../../api/types";

const base: PortfolioSignalsResponse = {
  as_of: "2026-11-21",
  market_regime: { benchmark: "NIFTY 50", state: "Risk-off", risk_on: false, detail: "NIFTY 50: below its 200-day average" },
  recommendations_enabled: false,
  disclaimer: "Signals describe recent price behaviour; they are information, not investment advice.",
  positions: [],
  attention: [
    { severity: "high", symbol: "NSE:TCS", title: "High concentration", detail: "45% of portfolio value in one position" },
    { severity: "info", symbol: "NSE:INFY", title: "Momentum shift", detail: "Momentum moved from mixed to weakening" },
  ],
};

describe("AttentionList", () => {
  it("lists items by severity with their numbers and the market regime", () => {
    render(<AttentionList signals={base} />);
    expect(screen.getByText("Risk-off")).toBeInTheDocument();
    expect(screen.getByText(/45% of portfolio value in one position/)).toBeInTheDocument();
    expect(screen.getByText(/Momentum moved from mixed to weakening/)).toBeInTheDocument();
    expect(screen.getByText(/information, not investment advice/)).toBeInTheDocument();
  });

  it("says when nothing needs attention", () => {
    render(<AttentionList signals={{ ...base, attention: [] }} />);
    expect(screen.getByText("Nothing needs attention right now.")).toBeInTheDocument();
  });
});

describe("SignalBadges", () => {
  it("explains a holding without enough history", () => {
    render(
      <SignalBadges
        signals={{ symbol: "NEW", name: "New", weight_pct: 1, drawdown_pct: null, sessions: 10, momentum: null, volatility: null, trend: null, range: null, valuation: null }}
      />,
    );
    expect(screen.getByText("Not enough price history")).toBeInTheDocument();
  });
});
