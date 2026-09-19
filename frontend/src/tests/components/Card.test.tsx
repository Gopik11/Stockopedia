import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Card } from "../../components/ui/Card";

describe("Card", () => {
  it("renders a title and children", () => {
    render(
      <Card title="Positions">
        <p>content</p>
      </Card>,
    );
    expect(screen.getByText("Positions")).toBeInTheDocument();
    expect(screen.getByText("content")).toBeInTheDocument();
  });

  it("omits the title heading when none is provided", () => {
    render(<Card>content only</Card>);
    expect(screen.queryByRole("heading")).not.toBeInTheDocument();
  });
});
