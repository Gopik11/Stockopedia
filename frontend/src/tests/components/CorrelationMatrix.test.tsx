import { render, screen, fireEvent } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { CorrelationMatrix } from "../../components/analytics/CorrelationMatrix";

const result = {
  symbols: ["AAPL", "MSFT"],
  matrix: [
    [1, 0.6234],
    [0.6234, 1],
  ],
};

describe("CorrelationMatrix", () => {
  it("shows a placeholder message when there is no result", () => {
    render(<CorrelationMatrix result={null} />);
    expect(screen.getByText(/run a correlation calculation/i)).toBeInTheDocument();
  });

  it("renders every cell's rounded value without hovering", () => {
    render(<CorrelationMatrix result={result} />);
    expect(screen.getAllByText("1.00")).toHaveLength(2);
    expect(screen.getAllByText("0.62")).toHaveLength(2);
  });

  it("shows a tooltip with the row/column pair and full-precision value on hover, and clears it on leave", () => {
    render(<CorrelationMatrix result={result} />);
    const cell = screen.getAllByText("0.62")[0];

    fireEvent.mouseEnter(cell);
    expect(screen.getByText("AAPL × MSFT")).toBeInTheDocument();
    expect(screen.getByText("0.6234")).toBeInTheDocument();

    fireEvent.mouseLeave(cell);
    expect(screen.queryByText("AAPL × MSFT")).not.toBeInTheDocument();
    expect(screen.queryByText("0.6234")).not.toBeInTheDocument();
  });
});
