import { useWebSocketChannel } from "./useWebSocketChannel";

export interface AICommentaryMessage {
  commentary: string;
  key_insights: string[];
  triggered_by: string | null;
  timestamp: string;
}

interface AISnapshotMessage {
  type: "snapshot";
  latest: AICommentaryMessage | null;
}

type AIMessage = AISnapshotMessage | AICommentaryMessage;

export function useAIStream() {
  const { messages, connected, error } = useWebSocketChannel<AIMessage>("/ws/ai", 100);

  const commentaries: AICommentaryMessage[] = [];
  for (const message of messages) {
    if ("type" in message && message.type === "snapshot") {
      if (message.latest) commentaries.push(message.latest);
    } else if ("commentary" in message) {
      commentaries.push(message);
    }
  }

  return { commentaries, latest: commentaries[commentaries.length - 1] ?? null, connected, error };
}
