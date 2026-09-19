import { act, renderHook, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useVolatilityForecast } from "../../hooks/usePredictive";
import { predictiveApi } from "../../api/predictive";
import type { VolatilityForecastResponse } from "../../api/types";

vi.mock("../../api/predictive", () => ({
  predictiveApi: {
    volatility: vi.fn(),
  },
}));

const SAMPLE_RESPONSE: VolatilityForecastResponse = {
  ewma_series: [0.1, 0.12],
  ewma_current: 0.12,
  rolling_series: [0.11, 0.13],
  garch: { omega: 0.0001, alpha: 0.08, beta: 0.9, persistence: 0.98 },
  garch_forecast: [0.13, 0.135],
  egarch: { omega: -0.1, alpha: 0.1, gamma: -0.05, beta: 0.95 },
  egarch_forecast: [0.14, 0.145],
  spike_warning: false,
  spike_message: null,
};

describe("useVolatilityForecast", () => {
  afterEach(() => {
    vi.clearAllMocks();
  });

  it("computes a forecast and exposes the result", async () => {
    vi.mocked(predictiveApi.volatility).mockResolvedValue(SAMPLE_RESPONSE);

    const { result } = renderHook(() => useVolatilityForecast());
    expect(result.current.data).toBeNull();

    await act(async () => {
      await result.current.compute({ prices: [100, 101, 99, 102] });
    });

    expect(predictiveApi.volatility).toHaveBeenCalledWith({ prices: [100, 101, 99, 102] });
    await waitFor(() => expect(result.current.data).toEqual(SAMPLE_RESPONSE));
    expect(result.current.loading).toBe(false);
    expect(result.current.error).toBeNull();
  });

  it("surfaces an error when the request fails", async () => {
    vi.mocked(predictiveApi.volatility).mockRejectedValue(new Error("bad request"));

    const { result } = renderHook(() => useVolatilityForecast());

    await act(async () => {
      await result.current.compute({ prices: [100, 101] }).catch(() => {});
    });

    await waitFor(() => expect(result.current.error?.message).toBe("bad request"));
    expect(result.current.data).toBeNull();
  });
});
