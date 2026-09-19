import { useWebSocketChannel } from "./useWebSocketChannel";
import type { StreamRiskEvent } from "../api/types";

interface AlertsSnapshotMessage {
  type: "snapshot";
  events: StreamRiskEvent[];
}

type AlertMessage = AlertsSnapshotMessage | StreamRiskEvent;

export function useRiskStream() {
  const { messages, connected, error } = useWebSocketChannel<AlertMessage>("/ws/alerts", 200);

  const events: StreamRiskEvent[] = [];
  for (const message of messages) {
    if ("events" in message) {
      events.push(...message.events);
    } else {
      events.push(message);
    }
  }

  return { events, connected, error };
}
