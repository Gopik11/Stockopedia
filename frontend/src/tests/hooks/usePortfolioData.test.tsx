import { renderHook, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { usePortfolioData } from "../../hooks/usePortfolioData";
import { predictiveApi } from "../../api/predictive";
import type { PortfolioDataResponse } from "../../api/types";

vi.mock("../../api/predictive", () => ({
  predictiveApi: {
    portfolioData: vi.fn(),
  },
}));

const SAMPLE_RESPONSE: PortfolioDataResponse = {
  symbols: ["AAPL", "MSFT"],
  prices_by_symbol: { AAPL: [100, 101, 102], MSFT: [200, 201, 202] },
  dates_by_symbol: { AAPL: ["2026-01-01", "2026-01-02", "2026-01-05"], MSFT: ["2026-01-01", "2026-01-02", "2026-01-05"] },
  returns_by_symbol: { AAPL: [0.01, 0.01], MSFT: [0.005, 0.005] },
  factor_returns: { market: [0.0075, 0.0075] },
  weights: { AAPL: 1000, MSFT: 2000 },
  skipped_symbols: [],
  min_history_length: 35,
  sector_by_symbol: { AAPL: "Technology", MSFT: "Technology" },
  forecasts_by_symbol: {},
  forecast: null,
  weak_share_by_horizon: {},
};

describe("usePortfolioData", () => {
  afterEach(() => {
    vi.clearAllMocks();
  });

  it("does not call the API and returns null data when no account is selected", async () => {
    const { result } = renderHook(() => usePortfolioData(null));

    await waitFor(() => expect(result.current.loading).toBe(false));
    expect(result.current.portfolioData).toBeNull();
    expect(predictiveApi.portfolioData).not.toHaveBeenCalled();
  });

  it("fetches real portfolio data once an account id is provided", async () => {
    vi.mocked(predictiveApi.portfolioData).mockResolvedValue(SAMPLE_RESPONSE);

    const { result } = renderHook(() => usePortfolioData(1));

    await waitFor(() => expect(result.current.portfolioData).toEqual(SAMPLE_RESPONSE));
    expect(predictiveApi.portfolioData).toHaveBeenCalledWith(1);
    expect(result.current.loading).toBe(false);
    expect(result.current.error).toBeNull();
  });

  it("surfaces an error when the request fails", async () => {
    vi.mocked(predictiveApi.portfolioData).mockRejectedValue(new Error("not found"));

    const { result } = renderHook(() => usePortfolioData(99));

    await waitFor(() => expect(result.current.error?.message).toBe("not found"));
    expect(result.current.portfolioData).toBeNull();
  });
});
