import { act, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { MarketProvider, useMarket } from "../../market/MarketProvider";
import { formatMoney, setActiveMarket } from "../../market/format";
import { US_MARKET } from "../../market/types";
import { apiRequest } from "../../api/client";

vi.mock("../../api/client", async (importOriginal) => ({
  ...(await importOriginal<typeof import("../../api/client")>()),
  apiRequest: vi.fn(),
}));

function Probe() {
  const market = useMarket();
  return (
    <div>
      <span data-testid="brand">{market.brand_name}</span>
      <span data-testid="money">{formatMoney(1500)}</span>
    </div>
  );
}

describe("MarketProvider", () => {
  afterEach(() => {
    setActiveMarket(US_MARKET);
    vi.clearAllMocks();
  });

  it("loads the deployment's market before rendering anything", async () => {
    vi.mocked(apiRequest).mockResolvedValue({
      ...US_MARKET,
      code: "IN",
      brand_name: "StockNova India",
      currency: "INR",
      locale: "en-IN",
    });
    render(
      <MarketProvider>
        <Probe />
      </MarketProvider>,
    );
    expect(screen.queryByTestId("brand")).toBeNull(); // nothing renders with the wrong market
    await act(async () => {});

    expect(apiRequest).toHaveBeenCalledWith("/market", { skipAuthRefresh: true });
    expect(screen.getByTestId("brand").textContent).toBe("StockNova India");
    expect(screen.getByTestId("money").textContent).toBe("₹1,500.00");
    expect(document.title).toBe("StockNova India");
  });

  it("falls back to the US profile if /market fails", async () => {
    vi.mocked(apiRequest).mockRejectedValue(new Error("offline"));
    render(
      <MarketProvider>
        <Probe />
      </MarketProvider>,
    );
    await act(async () => {});
    expect(screen.getByTestId("brand").textContent).toBe("StockNova");
    expect(screen.getByTestId("money").textContent).toBe("$1,500.00");
  });

  it("defaults to US without a provider (as every existing component test runs)", () => {
    render(<Probe />);
    expect(screen.getByTestId("brand").textContent).toBe("StockNova");
  });
});
