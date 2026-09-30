import { useCallback, useEffect, useState } from "react";
import { ApiError } from "../../api/client";
import { stockSignalsApi } from "../../api/stockSignals";
import type { RunStatusResponse } from "../../api/types";
import { Button } from "../ui/Button";
import { Card } from "../ui/Card";
import { ErrorBanner } from "../ui/ErrorBanner";

export const STATUS_POLL_INTERVAL_MS = 30_000;

/** Superadmin-only control for the platform-wide Stock Signals job. */
export function StockSignalsRunCard() {
  const [status, setStatus] = useState<RunStatusResponse | null>(null);
  const [starting, setStarting] = useState(false);
  // POST /run returns before the background task takes the run lock, so keep
  // polling after a start until a later poll reports the run finished.
  const [watchingRun, setWatchingRun] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setStatus(await stockSignalsApi.status());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load Stock Signals status");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const runActive = watchingRun || Boolean(status?.run_in_progress);

  useEffect(() => {
    if (!runActive) return;
    const timer = window.setInterval(async () => {
      try {
        const latest = await stockSignalsApi.status();
        setStatus(latest);
        if (!latest.run_in_progress) setWatchingRun(false);
      } catch {
        // A transient failure shouldn't end the watch; the next tick retries.
      }
    }, STATUS_POLL_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [runActive]);

  async function runNow() {
    setStarting(true);
    setError(null);
    try {
      await stockSignalsApi.run();
      setWatchingRun(true);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not start a run");
    } finally {
      setStarting(false);
    }
  }

  return (
    <Card title="Stock Signals">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="text-sm text-slate-600">
          {status?.last_run_date ? (
            <p>
              Last run {status.last_run_date} · {status.last_run_symbols} symbols scored
            </p>
          ) : (
            <p>No runs yet.</p>
          )}
          <p className="mt-1 text-xs text-slate-400">
            Runs automatically on weekdays after the US close. A manual run scores the full S&P 500 and takes roughly
            15-25 minutes.
          </p>
        </div>
        <Button variant="secondary" onClick={runNow} disabled={starting || runActive}>
          {runActive ? "Run in progress…" : starting ? "Starting…" : "Run now"}
        </Button>
      </div>
      {error && (
        <div className="mt-3">
          <ErrorBanner message={error} />
        </div>
      )}
    </Card>
  );
}
