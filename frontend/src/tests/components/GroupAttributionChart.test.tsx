import { render, screen, fireEvent } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { GroupAttributionChart } from "../../components/attribution/GroupAttributionChart";

describe("GroupAttributionChart", () => {
  it("shows the empty-state message when there is no data", () => {
    render(<GroupAttributionChart data={{}} />);
    expect(screen.getByText(/no attribution data yet/i)).toBeInTheDocument();
  });

  it("renders a bar with its value always visible, even without hovering", () => {
    render(<GroupAttributionChart data={{ AAPL: 0.42, MSFT: -0.1 }} />);
    expect(screen.getByText("AAPL")).toBeInTheDocument();
    expect(screen.getByText("42.00%")).toBeInTheDocument();
    expect(screen.getByText("MSFT")).toBeInTheDocument();
    expect(screen.getByText("-10.00%")).toBeInTheDocument();
  });

  it("shows a tooltip with the group name and value on hover, and hides it on mouse leave", () => {
    render(<GroupAttributionChart data={{ AAPL: 0.42 }} />);
    const row = screen.getByText("AAPL").closest("div")!;

    fireEvent.mouseEnter(row);
    expect(screen.getAllByText("AAPL").length).toBeGreaterThanOrEqual(2); // side label + tooltip
    expect(screen.getAllByText("42.00%").length).toBeGreaterThanOrEqual(2); // side value + tooltip

    fireEvent.mouseLeave(row);
    expect(screen.getAllByText("AAPL")).toHaveLength(1);
  });
});
