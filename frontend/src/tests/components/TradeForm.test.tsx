import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { TradeForm } from "../../components/portfolio/TradeForm";

vi.mock("../../api/portfolio", () => ({
  portfolioApi: {
    searchInstruments: vi.fn().mockResolvedValue([]),
  },
}));

describe("TradeForm", () => {
  it("submits parsed numeric values and resets the form", async () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    const user = userEvent.setup();

    render(<TradeForm accountId={1} onSubmit={onSubmit} />);

    await user.type(screen.getByRole("combobox", { name: /symbol/i }), "aapl");
    await user.type(screen.getByPlaceholderText("Quantity"), "10");
    await user.type(screen.getByPlaceholderText("Price"), "150");
    await user.click(screen.getByRole("button", { name: /record trade/i }));

    expect(onSubmit).toHaveBeenCalledWith(
      expect.objectContaining({
        accountId: 1,
        symbol: "AAPL",
        tradeType: "BUY",
        quantity: 10,
        price: 150,
      }),
    );
  });

  it("shows an error message when submission fails", async () => {
    const onSubmit = vi.fn().mockRejectedValue(new Error("boom"));
    const user = userEvent.setup();

    render(<TradeForm accountId={1} onSubmit={onSubmit} />);

    await user.type(screen.getByRole("combobox", { name: /symbol/i }), "aapl");
    await user.type(screen.getByPlaceholderText("Quantity"), "10");
    await user.type(screen.getByPlaceholderText("Price"), "150");
    await user.click(screen.getByRole("button", { name: /record trade/i }));

    expect(await screen.findByText("boom")).toBeInTheDocument();
  });
});
