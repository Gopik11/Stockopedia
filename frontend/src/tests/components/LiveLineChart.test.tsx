import { render, screen, fireEvent } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { LiveLineChart } from "../../components/market/LiveLineChart";
import type { PricePoint } from "../../hooks/useMarketStream";

const points: PricePoint[] = [
  { price: 100, timestamp: "2026-01-01T14:30:00Z" },
  { price: 105, timestamp: "2026-01-01T14:30:01Z" },
  { price: 102, timestamp: "2026-01-01T14:30:02Z" },
];

beforeEach(() => {
  vi.spyOn(SVGElement.prototype, "getBoundingClientRect").mockReturnValue({
    width: 400,
    height: 100,
    left: 0,
    top: 0,
    right: 400,
    bottom: 100,
    x: 0,
    y: 0,
    toJSON: () => {},
  } as DOMRect);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("LiveLineChart", () => {
  it("shows a waiting message with fewer than 2 points", () => {
    render(<LiveLineChart symbol="AAPL" points={[points[0]]} />);
    expect(screen.getByText(/waiting for enough ticks/i)).toBeInTheDocument();
  });

  it("shows static min/max labels", () => {
    render(<LiveLineChart symbol="AAPL" points={points} />);
    expect(screen.getByText("Max: $105.00")).toBeInTheDocument();
    expect(screen.getByText("Min: $100.00")).toBeInTheDocument();
  });

  it("shows a hover tooltip with the real price and timestamp at the nearest point", () => {
    render(<LiveLineChart symbol="AAPL" points={points} />);
    const svg = screen.getByRole("img", { name: "AAPL live price" });

    // width=400, 3 points -> index 1 (price 105) sits at x=200.
    fireEvent.mouseMove(svg, { clientX: 200, clientY: 50 });

    expect(screen.getByText("$105.00")).toBeInTheDocument();
  });

  it("hides the tooltip on mouse leave", () => {
    render(<LiveLineChart symbol="AAPL" points={points} />);
    const svg = screen.getByRole("img", { name: "AAPL live price" });

    fireEvent.mouseMove(svg, { clientX: 200, clientY: 50 });
    expect(screen.getByText("$105.00")).toBeInTheDocument();

    fireEvent.mouseLeave(svg);
    expect(screen.queryByText("$105.00")).not.toBeInTheDocument();
  });
});
