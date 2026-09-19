import { render, screen, fireEvent } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { FactorExposureChart } from "../../components/factors/FactorExposureChart";

describe("FactorExposureChart", () => {
  it("shows the empty-state message when there is no data", () => {
    render(<FactorExposureChart exposures={{}} />);
    expect(screen.getByText(/compute factor exposures/i)).toBeInTheDocument();
  });

  it("renders a bar with its raw value always visible, even without hovering", () => {
    render(<FactorExposureChart exposures={{ market: 1.23, size: -0.45 }} />);
    expect(screen.getByText("market")).toBeInTheDocument();
    expect(screen.getByText("1.23")).toBeInTheDocument();
    expect(screen.getByText("size")).toBeInTheDocument();
    expect(screen.getByText("-0.45")).toBeInTheDocument();
  });

  it("shows a tooltip with the factor name and value on hover, and hides it on mouse leave", () => {
    render(<FactorExposureChart exposures={{ market: 1.23 }} />);
    const row = screen.getByText("market").closest("div")!;

    fireEvent.mouseEnter(row);
    expect(screen.getAllByText("market").length).toBeGreaterThanOrEqual(2); // side label + tooltip
    expect(screen.getByText("1.230")).toBeInTheDocument(); // tooltip's 3-decimal formatting

    fireEvent.mouseLeave(row);
    expect(screen.getAllByText("market")).toHaveLength(1);
    expect(screen.queryByText("1.230")).not.toBeInTheDocument();
  });
});
