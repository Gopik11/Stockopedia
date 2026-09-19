import { render, screen, fireEvent } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { MLConfusionMatrix } from "../../components/performance/MLConfusionMatrix";

describe("MLConfusionMatrix", () => {
  it("shows a placeholder message when there are no evaluated calls", () => {
    render(
      <MLConfusionMatrix matrix={{ true_positives: 0, false_positives: 0, false_negatives: 0, true_negatives: 0 }} />,
    );
    expect(screen.getByText(/no evaluated ML directional calls yet/i)).toBeInTheDocument();
  });

  it("renders all four counts and the total", () => {
    render(
      <MLConfusionMatrix matrix={{ true_positives: 3, false_positives: 1, false_negatives: 2, true_negatives: 4 }} />,
    );

    expect(screen.getByText("3")).toBeInTheDocument();
    expect(screen.getByText("1")).toBeInTheDocument();
    expect(screen.getByText("2")).toBeInTheDocument();
    expect(screen.getByText("4")).toBeInTheDocument();
    expect(screen.getByText(/10 evaluated ML directional call/)).toBeInTheDocument();
  });

  it("shows a tooltip with the count and its share of the total on hover, and clears it on leave", () => {
    render(
      <MLConfusionMatrix matrix={{ true_positives: 3, false_positives: 1, false_negatives: 2, true_negatives: 4 }} />,
    );
    const cell = screen.getByText("3").closest("div")!;

    fireEvent.mouseEnter(cell);
    expect(screen.getByText(/3 calls \(30\.0% of total\)/)).toBeInTheDocument();

    fireEvent.mouseLeave(cell);
    expect(screen.queryByText(/of total/)).not.toBeInTheDocument();
  });
});
