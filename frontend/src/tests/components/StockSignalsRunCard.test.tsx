import { act, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { STATUS_POLL_INTERVAL_MS, StockSignalsRunCard } from "../../components/platform/StockSignalsRunCard";
import { stockSignalsApi } from "../../api/stockSignals";
import type { RunStatusResponse } from "../../api/types";

vi.mock("../../api/stockSignals", () => ({
  stockSignalsApi: {
    getLatest: vi.fn(),
    run: vi.fn(),
    status: vi.fn(),
  },
}));

function status(runInProgress: boolean, lastRunDate: string | null = "2026-09-29"): RunStatusResponse {
  return {
    run_in_progress: runInProgress,
    last_run_date: lastRunDate,
    last_run_symbols: lastRunDate ? 503 : 0,
    last_computed_at: lastRunDate ? "2026-09-29T22:30:00+00:00" : null,
  };
}

async function flush() {
  await act(async () => {
    await Promise.resolve();
  });
}

describe("StockSignalsRunCard", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.clearAllMocks();
  });

  it("shows the last run and starts a run, polling until it finishes", async () => {
    vi.mocked(stockSignalsApi.status)
      .mockResolvedValueOnce(status(false))
      .mockResolvedValueOnce(status(false)) // right after POST: lock not taken yet
      .mockResolvedValueOnce(status(true))
      .mockResolvedValueOnce(status(false, "2026-09-30"));
    vi.mocked(stockSignalsApi.run).mockResolvedValue({ started: true, message: "Run started" });
    render(<StockSignalsRunCard />);
    await flush();
    expect(screen.getByText(/Last run 2026-09-29 · 503 symbols scored/)).toBeInTheDocument();

    await act(async () => {
      screen.getByRole("button", { name: "Run now" }).click();
    });
    await flush();
    expect(stockSignalsApi.run).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("button", { name: "Run in progress…" })).toBeDisabled();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(STATUS_POLL_INTERVAL_MS);
    });
    expect(screen.getByRole("button", { name: "Run in progress…" })).toBeDisabled();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(STATUS_POLL_INTERVAL_MS);
    });
    expect(screen.getByRole("button", { name: "Run now" })).toBeEnabled();
    expect(screen.getByText(/Last run 2026-09-30/)).toBeInTheDocument();
  });

  it("shows an empty state before the first run", async () => {
    vi.mocked(stockSignalsApi.status).mockResolvedValue(status(false, null));
    render(<StockSignalsRunCard />);
    await flush();
    expect(screen.getByText("No runs yet.")).toBeInTheDocument();
  });
});
