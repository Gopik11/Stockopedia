import { act, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { HiddenGemsRunCard, STATUS_POLL_INTERVAL_MS } from "../../components/platform/HiddenGemsRunCard";
import { hiddenGemsApi } from "../../api/hiddenGems";
import type { HiddenGemsScanStatus } from "../../api/types";

vi.mock("../../api/hiddenGems", () => ({
  hiddenGemsApi: {
    getLatest: vi.fn(),
    getFacets: vi.fn(),
    run: vi.fn(),
    status: vi.fn(),
  },
}));

function status(overrides: Partial<HiddenGemsScanStatus> = {}): HiddenGemsScanStatus {
  return {
    run_in_progress: false,
    stock_signals_running: false,
    last_scan_date: "2026-10-03",
    last_scan_status: "complete",
    universe_size: 3412,
    finalists: 500,
    started_at: "2026-10-03T14:00:00+00:00",
    finished_at: "2026-10-03T15:10:00+00:00",
    ...overrides,
  };
}

async function flush() {
  await act(async () => {
    await Promise.resolve();
  });
}

describe("HiddenGemsRunCard", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
    vi.clearAllMocks();
  });

  it("starts a scan and polls until it finishes", async () => {
    vi.mocked(hiddenGemsApi.status)
      .mockResolvedValueOnce(status())
      .mockResolvedValueOnce(status()) // right after POST: lock not taken yet
      .mockResolvedValueOnce(status({ run_in_progress: true }))
      .mockResolvedValueOnce(status({ last_scan_date: "2026-10-10" }));
    vi.mocked(hiddenGemsApi.run).mockResolvedValue({ started: true, message: "Scan started" });
    render(<HiddenGemsRunCard />);
    await flush();
    expect(screen.getByText(/Last scan 2026-10-03 \(complete\)/)).toBeInTheDocument();

    await act(async () => {
      screen.getByRole("button", { name: "Run now" }).click();
    });
    await flush();
    expect(screen.getByRole("button", { name: "Scan in progress…" })).toBeDisabled();

    await act(async () => {
      await vi.advanceTimersByTimeAsync(STATUS_POLL_INTERVAL_MS);
    });
    expect(screen.getByRole("button", { name: "Scan in progress…" })).toBeDisabled();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(STATUS_POLL_INTERVAL_MS);
    });
    expect(screen.getByRole("button", { name: "Run now" })).toBeEnabled();
    expect(screen.getByText(/Last scan 2026-10-10/)).toBeInTheDocument();
  });

  it("is disabled while a Stock Signals run is in progress", async () => {
    vi.mocked(hiddenGemsApi.status).mockResolvedValue(status({ stock_signals_running: true }));
    render(<HiddenGemsRunCard />);
    await flush();
    expect(screen.getByRole("button", { name: "Run now" })).toBeDisabled();
    expect(screen.getByText(/Stock Signals run is in progress/)).toBeInTheDocument();
  });
});
