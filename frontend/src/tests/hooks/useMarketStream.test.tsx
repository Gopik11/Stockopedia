import { act, renderHook, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useMarketStream } from "../../hooks/useMarketStream";

class FakeWebSocket {
  static instances: FakeWebSocket[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onerror: (() => void) | null = null;
  onclose: (() => void) | null = null;

  constructor() {
    FakeWebSocket.instances.push(this);
  }

  close() {
    this.onclose?.();
  }

  emitMessage(data: unknown) {
    this.onmessage?.({ data: JSON.stringify(data) });
  }
}

describe("useMarketStream", () => {
  beforeEach(() => {
    FakeWebSocket.instances = [];
    vi.stubGlobal("WebSocket", FakeWebSocket);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("merges a snapshot message into prices", async () => {
    const { result } = renderHook(() => useMarketStream());
    const socket = FakeWebSocket.instances[0];

    act(() => socket.emitMessage({ type: "snapshot", prices: { AAPL: 150, MSFT: 300 } }));

    await waitFor(() => expect(result.current.prices.AAPL).toBe(150));
    expect(result.current.prices.MSFT).toBe(300);
  });

  it("applies a price tick on top of the snapshot and builds history", async () => {
    const { result } = renderHook(() => useMarketStream());
    const socket = FakeWebSocket.instances[0];

    act(() => {
      socket.emitMessage({ type: "snapshot", prices: { AAPL: 150 } });
      socket.emitMessage({ symbol: "AAPL", price: 152.5, timestamp: "2026-01-01T00:00:00Z" });
    });

    await waitFor(() => expect(result.current.prices.AAPL).toBe(152.5));
    expect(result.current.history.AAPL).toHaveLength(1);
    expect(result.current.history.AAPL[0].price).toBe(152.5);
  });

  it("captures exchange and market-open metadata from a price tick", async () => {
    const { result } = renderHook(() => useMarketStream());
    const socket = FakeWebSocket.instances[0];

    act(() => {
      socket.emitMessage({
        symbol: "AAPL",
        price: 152.5,
        timestamp: "2026-01-01T15:00:00Z",
        exchange: "NASDAQ",
        market_open: true,
      });
    });

    await waitFor(() => expect(result.current.meta.AAPL).toBeDefined());
    expect(result.current.meta.AAPL).toEqual({
      exchange: "NASDAQ",
      marketOpen: true,
      lastUpdated: "2026-01-01T15:00:00Z",
    });
  });
});
