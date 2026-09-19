import { act, renderHook, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useWebSocketChannel } from "../../hooks/useWebSocketChannel";

class FakeWebSocket {
  static instances: FakeWebSocket[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onerror: (() => void) | null = null;
  onclose: (() => void) | null = null;
  url: string;

  constructor(url: string) {
    this.url = url;
    FakeWebSocket.instances.push(this);
  }

  close() {
    this.onclose?.();
  }

  emitOpen() {
    this.onopen?.();
  }

  emitMessage(data: unknown) {
    this.onmessage?.({ data: JSON.stringify(data) });
  }
}

describe("useWebSocketChannel", () => {
  beforeEach(() => {
    FakeWebSocket.instances = [];
    vi.stubGlobal("WebSocket", FakeWebSocket);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("connects and tracks incoming messages", async () => {
    const { result } = renderHook(() => useWebSocketChannel<{ symbol: string }>("/ws/market"));

    const socket = FakeWebSocket.instances[0];
    act(() => socket.emitOpen());

    await waitFor(() => expect(result.current.connected).toBe(true));

    act(() => socket.emitMessage({ symbol: "AAPL" }));

    await waitFor(() => expect(result.current.latest).toEqual({ symbol: "AAPL" }));
    expect(result.current.messages).toHaveLength(1);
  });

  it("caps stored messages at maxMessages", async () => {
    const { result } = renderHook(() => useWebSocketChannel<{ i: number }>("/ws/market", 2));
    const socket = FakeWebSocket.instances[0];
    act(() => socket.emitOpen());

    act(() => {
      socket.emitMessage({ i: 1 });
      socket.emitMessage({ i: 2 });
      socket.emitMessage({ i: 3 });
    });

    await waitFor(() => expect(result.current.messages).toHaveLength(2));
    expect(result.current.messages).toEqual([{ i: 2 }, { i: 3 }]);
  });

  it("marks disconnected on close", async () => {
    const { result } = renderHook(() => useWebSocketChannel<{ i: number }>("/ws/market"));
    const socket = FakeWebSocket.instances[0];
    act(() => socket.emitOpen());
    await waitFor(() => expect(result.current.connected).toBe(true));

    act(() => socket.close());

    await waitFor(() => expect(result.current.connected).toBe(false));
  });

  it("reports an error via onerror", async () => {
    const { result } = renderHook(() => useWebSocketChannel<{ i: number }>("/ws/market"));
    const socket = FakeWebSocket.instances[0];
    act(() => socket.onerror?.());

    await waitFor(() => expect(result.current.error).not.toBeNull());
  });
});
