import { useEffect, useState } from "react";
import { readStoredAuth } from "../api/client";

const WS_BASE_URL = import.meta.env.VITE_WS_BASE_URL ?? "ws://localhost:8000";

export interface WebSocketChannelState<T> {
  messages: T[];
  latest: T | null;
  connected: boolean;
  error: string | null;
}

export function useWebSocketChannel<T>(path: string, maxMessages = 50): WebSocketChannelState<T> {
  const [state, setState] = useState<WebSocketChannelState<T>>({
    messages: [],
    latest: null,
    connected: false,
    error: null,
  });

  useEffect(() => {
    // Browsers can't set custom headers on a WebSocket handshake, so the access token
    // travels as a `?token=` query param instead of an Authorization header — the
    // backend's WebSocket routes read it the same way (see auth.dependencies.get_current_user_ws).
    const accessToken = readStoredAuth().access_token;
    const url = accessToken
      ? `${WS_BASE_URL}${path}?token=${encodeURIComponent(accessToken)}`
      : `${WS_BASE_URL}${path}`;
    const socket = new WebSocket(url);

    socket.onopen = () => {
      setState((prev) => ({ ...prev, connected: true, error: null }));
    };

    socket.onmessage = (event: MessageEvent<string>) => {
      try {
        const parsed = JSON.parse(event.data) as T;
        setState((prev) => ({
          ...prev,
          latest: parsed,
          messages: [...prev.messages, parsed].slice(-maxMessages),
        }));
      } catch {
        // Malformed frame; ignore rather than crash the stream.
      }
    };

    socket.onerror = () => {
      setState((prev) => ({ ...prev, error: "WebSocket connection error" }));
    };

    socket.onclose = () => {
      setState((prev) => ({ ...prev, connected: false }));
    };

    return () => {
      socket.close();
    };
  }, [path, maxMessages]);

  return state;
}
