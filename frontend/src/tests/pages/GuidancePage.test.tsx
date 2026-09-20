import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { GuidancePage } from "../../pages/GuidancePage";

const MODULES = [
  {
    key: "volatility",
    title: "Volatility Analytics (EWMA, GARCH, EGARCH, Rolling Realized Volatility)",
    what_it_does: "Measures how much a price has been swinging around.",
    why_it_matters: "Helps size expectations for how much a position might move.",
    how_to_interpret: "Shown as an annualized percentage, bucketed into calm/moderate/elevated/turbulent.",
    high_low_implications: "Higher means a wider realistic range of outcomes in both directions.",
    limitations: "Backward-looking, not a prediction of a specific future move.",
  },
  {
    key: "risk_scoring",
    title: "Risk Scoring",
    what_it_does: "Computes a 0-100 health score from triggered alert conditions.",
    why_it_matters: "A fast way to gauge overall portfolio health.",
    how_to_interpret: "100 means no triggered conditions at all.",
    high_low_implications: "Lower means more, or more severe, conditions are currently triggered.",
    limitations: "Only reflects the specific conditions StockNova currently checks for.",
  },
];

const askMock = vi.fn().mockResolvedValue({
  question: "What does GARCH mean?",
  answer: "GARCH forecasts volatility based on how it has clustered historically.",
  disclaimer: "All insights provided are for educational and informational purposes only.",
});

vi.mock("../../hooks/useOnboarding", () => ({
  useModuleGuides: () => ({ modules: MODULES, disclaimer: "", loading: false, error: null }),
  useAskQuestion: () => ({ data: null, loading: false, error: null, ask: askMock }),
}));

function renderPage() {
  return render(
    <MemoryRouter>
      <GuidancePage />
    </MemoryRouter>,
  );
}

describe("GuidancePage", () => {
  it("renders a collapsed card per module and expands one on click", async () => {
    const user = userEvent.setup();
    renderPage();

    expect(screen.getByText(/Volatility Analytics/)).toBeInTheDocument();
    expect(screen.getByText(/Risk Scoring/)).toBeInTheDocument();
    expect(screen.queryByText(/Measures how much a price has been swinging/)).not.toBeInTheDocument();

    await user.click(screen.getByText(/Volatility Analytics/));
    expect(screen.getByText(/Measures how much a price has been swinging/)).toBeInTheDocument();
  });

  it("asks a question and renders the answer with its disclaimer", async () => {
    const user = userEvent.setup();
    renderPage();

    await user.type(screen.getByPlaceholderText(/What does a risk-off regime mean/), "What does GARCH mean?");
    await user.click(screen.getByRole("button", { name: /^ask$/i }));

    expect(askMock).toHaveBeenCalledWith("What does GARCH mean?");
    expect(await screen.findByText("Q: What does GARCH mean?")).toBeInTheDocument();
    expect(
      screen.getByText("GARCH forecasts volatility based on how it has clustered historically."),
    ).toBeInTheDocument();
    expect(
      screen.getByText("All insights provided are for educational and informational purposes only."),
    ).toBeInTheDocument();
  });
});
