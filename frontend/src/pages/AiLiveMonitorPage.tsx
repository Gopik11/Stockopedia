import { useEffect, useState } from "react";
import { Card } from "../components/ui/Card";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { LiveCommentaryFeed } from "../components/ai/LiveCommentaryFeed";
import { useAIStream } from "../hooks/useAIStream";
import { aiApi } from "../api/ai";
import type { LiveMonitorResponse } from "../api/types";

export function AiLiveMonitorPage() {
  const { commentaries, connected, error } = useAIStream();
  const [snapshot, setSnapshot] = useState<LiveMonitorResponse | null>(null);
  const [snapshotError, setSnapshotError] = useState<string | null>(null);

  useEffect(() => {
    aiApi
      .getLiveMonitor()
      .then(setSnapshot)
      .catch((err) => setSnapshotError(err instanceof Error ? err.message : "Failed to load live monitor"));
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-slate-900">AI Live Monitor</h1>
        <span className={`text-xs font-medium ${connected ? "text-green-600" : "text-red-600"}`}>
          {connected ? "● Live" : "○ Disconnected"}
        </span>
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}
      {snapshotError && <ErrorBanner message={snapshotError} />}

      <Card title="Live Commentary">
        <LiveCommentaryFeed commentaries={commentaries} />
      </Card>

      <Card title="Recent Risk Events (at page load)">
        {snapshot && snapshot.recent_events.length > 0 ? (
          <ul className="space-y-1 text-sm text-slate-600">
            {snapshot.recent_events.map((event, index) => (
              <li key={index}>
                [{event.severity}] {event.symbol ? `${event.symbol}: ` : ""}
                {event.message}
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-slate-400">No events recorded yet.</p>
        )}
      </Card>
    </div>
  );
}
