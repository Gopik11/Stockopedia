import { render, screen, fireEvent } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ComparisonLineChart } from "../../components/performance/ComparisonLineChart";

beforeEach(() => {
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
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("ComparisonLineChart", () => {
  it("shows a not-enough-data message with fewer than 2 overlapping points", () => {
    render(<ComparisonLineChart seriesA={[0.1]} seriesB={[0.05]} labelA="Portfolio" labelB="SPY" />);
    expect(screen.getByText(/not enough overlapping data/i)).toBeInTheDocument();
  });

  it("renders a legend for both series", () => {
    render(
      <ComparisonLineChart seriesA={[0, 0.1, 0.2]} seriesB={[0, 0.05, 0.1]} labelA="Your portfolio" labelB="SPY" />,
    );
    expect(screen.getByText("Your portfolio")).toBeInTheDocument();
    expect(screen.getByText("SPY")).toBeInTheDocument();
  });

  it("shows a hover tooltip with both series' values and the shared date label", () => {
    render(
      <ComparisonLineChart
        seriesA={[0, 0.1, 0.2]}
        seriesB={[0, 0.05, 0.1]}
        labelA="Your portfolio"
        labelB="SPY"
        labels={["2026-01-01", "2026-01-02", "2026-01-03"]}
        valueFormatter={(v) => `${(v * 100).toFixed(1)}%`}
      />,
    );
    const svg = screen.getByRole("img", { name: "Comparison chart" });

    // width=480, 3 points -> index 1 sits at x=240.
    fireEvent.mouseMove(svg, { clientX: 240, clientY: 50 });

    expect(screen.getByText("2026-01-02")).toBeInTheDocument();
    expect(screen.getByText(/Your portfolio: 10.0%/)).toBeInTheDocument();
    expect(screen.getByText(/SPY: 5.0%/)).toBeInTheDocument();
  });

  it("hides the tooltip on mouse leave", () => {
    render(<ComparisonLineChart seriesA={[0, 0.1]} seriesB={[0, 0.05]} labelA="Portfolio" labelB="SPY" />);
    const svg = screen.getByRole("img", { name: "Comparison chart" });

    fireEvent.mouseMove(svg, { clientX: 240, clientY: 50 });
    expect(screen.getByText(/Portfolio:/)).toBeInTheDocument();

    fireEvent.mouseLeave(svg);
    expect(screen.queryByText(/Portfolio:/)).not.toBeInTheDocument();
  });
});
