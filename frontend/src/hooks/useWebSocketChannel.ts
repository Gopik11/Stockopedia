import { useEffect, useState } from "react";
import { readStoredAuth } from "../api/client";

function getWebSocketBaseUrl(): string {
  const configured = import.meta.env.VITE_WS_BASE_URL?.trim();
  if (configured) return configured.endsWith("/") ? configured.slice(0, -1) : configured;

  // Production builds must never silently connect to localhost (the visitor's
  // own computer). Derive the backend origin from the configured API URL when
  // available, otherwise use the current HTTPS/HTTP host.
  const apiBase = import.meta.env.VITE_API_BASE_URL?.trim();
  if (apiBase) {
    const origin = new URL(apiBase, window.location.origin).origin;
    return origin.replace(/^http/, "ws");
  }
  return `${window.location.protocol === "https:" ? "wss:" : "ws:"}//${window.location.host}`;
}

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
    const wsBaseUrl = getWebSocketBaseUrl();
    const url = accessToken
      ? `${wsBaseUrl}${path}?token=${encodeURIComponent(accessToken)}`
      : `${wsBaseUrl}${path}`;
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
