import { render, screen, fireEvent } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ForecastLineChart } from "../../components/predictive/ForecastLineChart";

beforeEach(() => {
  vi.spyOn(SVGElement.prototype, "getBoundingClientRect").mockReturnValue({
    width: 480,
    height: 100,
    left: 0,
    top: 0,
    right: 480,
    bottom: 100,
    x: 0,
    y: 0,
    toJSON: () => {},
  } as DOMRect);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("ForecastLineChart", () => {
  it("shows a not-enough-data message with fewer than 2 points", () => {
    render(<ForecastLineChart series={[100]} />);
    expect(screen.getByText(/not enough data/i)).toBeInTheDocument();
  });

  it("shows static min/max range labels even without hovering", () => {
    render(<ForecastLineChart series={[10, 20, 30]} />);
    expect(screen.getByText("Max: 30.00")).toBeInTheDocument();
    expect(screen.getByText("Min: 10.00")).toBeInTheDocument();
  });

  it("shows a hover tooltip with the value and label nearest the mouse position", () => {
    render(<ForecastLineChart series={[10, 20, 30]} labels={["Jan 1", "Jan 2", "Jan 3"]} />);
    const svg = screen.getByRole("img", { name: "Forecast chart" });

    // width=480, 3 points -> index 1 (value 20) sits at x=240.
    fireEvent.mouseMove(svg, { clientX: 240, clientY: 50 });

    expect(screen.getByText("20.00")).toBeInTheDocument();
    expect(screen.getByText("Jan 2")).toBeInTheDocument();
  });

  it("hides the tooltip on mouse leave", () => {
    render(<ForecastLineChart series={[10, 20, 30]} />);
    const svg = screen.getByRole("img", { name: "Forecast chart" });

    fireEvent.mouseMove(svg, { clientX: 240, clientY: 50 });
    expect(screen.getByText("20.00")).toBeInTheDocument();

    fireEvent.mouseLeave(svg);
    expect(screen.queryByText("20.00")).not.toBeInTheDocument();
  });

  it("labels a hovered forecast-region point distinctly and applies a custom formatter", () => {
    render(
      <ForecastLineChart series={[10, 20]} forecastSeries={[25, 30]} valueFormatter={(v) => `${v}%`} />,
    );
    const svg = screen.getByRole("img", { name: "Forecast chart" });

    // combined = [10, 20, 25, 30] (width 480 across 4 points) -> rightmost (index 3) is the last forecast point.
    fireEvent.mouseMove(svg, { clientX: 480, clientY: 50 });

    expect(screen.getByText("30%")).toBeInTheDocument();
    expect(screen.getByText(/Forecast \+/)).toBeInTheDocument();
  });
});
