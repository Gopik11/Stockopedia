import { render, screen, fireEvent } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { FactorTable } from "../../components/factors/FactorTable";

const instrumentBetas = [{ symbol: "AAPL", betas: { alpha: 0.001234, market: 1.234567 } }];

describe("FactorTable", () => {
  it("shows the empty-state message with no data", () => {
    render(<FactorTable instrumentBetas={[]} />);
    expect(screen.getByText(/compute factor exposures/i)).toBeInTheDocument();
  });

  it("renders each cell's rounded value without hovering", () => {
    render(<FactorTable instrumentBetas={instrumentBetas} />);
    expect(screen.getByText("AAPL")).toBeInTheDocument();
    expect(screen.getByText("0.0012")).toBeInTheDocument();
    expect(screen.getByText("1.23")).toBeInTheDocument();
  });

  it("shows a full-precision tooltip on hover and clears it on leave", () => {
    render(<FactorTable instrumentBetas={instrumentBetas} />);
    const hoverTarget = screen.getByText("1.23").parentElement!;

    fireEvent.mouseEnter(hoverTarget);
    expect(screen.getByText("AAPL — market beta")).toBeInTheDocument();
    expect(screen.getByText("1.2346")).toBeInTheDocument();

    fireEvent.mouseLeave(hoverTarget);
    expect(screen.queryByText("AAPL — market beta")).not.toBeInTheDocument();
  });
});
