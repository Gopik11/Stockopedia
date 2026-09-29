import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { RUN_POLL_INTERVAL_MS, useStockSignals } from "../../hooks/useStockSignals";
import { stockSignalsApi } from "../../api/stockSignals";
import type { StockSignalsResponse } from "../../api/types";

vi.mock("../../api/stockSignals", () => ({
  stockSignalsApi: {
    getLatest: vi.fn(),
    run: vi.fn(),
  },
}));

function response(runInProgress: boolean, runDate: string | null = null): StockSignalsResponse {
  return {
    analysis_timestamp: "2026-09-29T22:30:00+00:00",
    subscription_tier: "enterprise",
    selected_stocks: [],
    run_date: runDate,
    universe: "S&P 500",
    universe_as_of: "2026-09-29",
    universe_size: 0,
    engine_version: "stock-signals-v1",
    selection_rule: "5 chosen at random from the top 100 by composite score",
    sentiment_source: "Headline sentiment is scored by an LLM from Yahoo Finance headlines.",
    disclaimer: "Analytical signals only — not investment advice.",
    run_in_progress: runInProgress,
    ranked: [],
  };
}

async function flush() {
  await act(async () => {
    await Promise.resolve();
  });
}

async function tick() {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(RUN_POLL_INTERVAL_MS);
  });
}

describe("useStockSignals", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.clearAllMocks();
  });

  it("does not poll when no run is in progress", async () => {
    vi.mocked(stockSignalsApi.getLatest).mockResolvedValue(response(false));
    const { result } = renderHook(() => useStockSignals());
    await flush();

    expect(result.current.runActive).toBe(false);
    await tick();
    await tick();
    expect(stockSignalsApi.getLatest).toHaveBeenCalledTimes(1);
  });

  it("polls while a run is in progress and stops once it finishes", async () => {
    vi.mocked(stockSignalsApi.getLatest)
      .mockResolvedValueOnce(response(true))
      .mockResolvedValueOnce(response(true))
      .mockResolvedValueOnce(response(false, "2026-09-29"));
    const { result } = renderHook(() => useStockSignals());
    await flush();
    expect(result.current.runActive).toBe(true);

    await tick();
    expect(stockSignalsApi.getLatest).toHaveBeenCalledTimes(2);
    await tick();
    expect(stockSignalsApi.getLatest).toHaveBeenCalledTimes(3);
    expect(result.current.runActive).toBe(false);
    expect(result.current.data?.run_date).toBe("2026-09-29");

    await tick();
    expect(stockSignalsApi.getLatest).toHaveBeenCalledTimes(3);
  });

  it("keeps watching after Run now even if the first refresh has not seen the lock yet", async () => {
    vi.mocked(stockSignalsApi.getLatest)
      .mockResolvedValueOnce(response(false)) // initial load
      .mockResolvedValueOnce(response(false)) // refresh right after POST: lock not taken yet
      .mockResolvedValueOnce(response(true))
      .mockResolvedValueOnce(response(false, "2026-09-29"));
    vi.mocked(stockSignalsApi.run).mockResolvedValue({ started: true, message: "Run started" });
    const { result } = renderHook(() => useStockSignals());
    await flush();

    await act(async () => {
      await result.current.runNow();
    });
    expect(result.current.runActive).toBe(true);
    expect(result.current.runMessage).toBe("Run started");

    await tick();
    expect(result.current.runActive).toBe(true);
    await tick();
    expect(result.current.runActive).toBe(false);
    expect(result.current.runMessage).toBeNull();
    expect(stockSignalsApi.getLatest).toHaveBeenCalledTimes(4);
  });

  it("keeps polling through a transient fetch failure", async () => {
    vi.mocked(stockSignalsApi.getLatest)
      .mockResolvedValueOnce(response(true))
      .mockRejectedValueOnce(new Error("Failed to fetch"))
      .mockResolvedValueOnce(response(false, "2026-09-29"));
    const { result } = renderHook(() => useStockSignals());
    await flush();

    await tick();
    expect(result.current.runActive).toBe(true);
    await tick();
    expect(result.current.runActive).toBe(false);
  });
});
