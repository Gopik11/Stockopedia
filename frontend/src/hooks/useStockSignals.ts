import { useCallback, useEffect, useState } from "react";
import { stockSignalsApi } from "../api/stockSignals";
import type { StockSignalsResponse } from "../api/types";

export const RUN_POLL_INTERVAL_MS = 30_000;

export function useStockSignals() {
  const [data, setData] = useState<StockSignalsResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [starting, setStarting] = useState(false);
  const [runMessage, setRunMessage] = useState<string | null>(null);
  const [error, setError] = useState<Error | null>(null);
  // Set after "Run now" succeeds. POST /run returns before the background
  // task takes the run lock, so the refresh right after it can still report
  // run_in_progress=false — keep polling until a later poll says it's done.
  const [watchingRun, setWatchingRun] = useState(false);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await stockSignalsApi.getLatest());
    } catch (err) {
      setError(err as Error);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const runActive = watchingRun || Boolean(data?.run_in_progress);

  useEffect(() => {
    if (!runActive) return;
    const timer = window.setInterval(async () => {
      try {
        const latest = await stockSignalsApi.getLatest();
        setData(latest);
        if (!latest.run_in_progress) {
          setWatchingRun(false);
          setRunMessage(null);
        }
      } catch {
        // A transient failure (e.g. a backend restart) shouldn't end the
        // watch; the next tick tries again.
      }
    }, RUN_POLL_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [runActive]);

  const runNow = useCallback(async () => {
    setStarting(true);
    setError(null);
    try {
      const result = await stockSignalsApi.run();
      setRunMessage(result.message);
      setWatchingRun(true);
      await refresh();
    } catch (err) {
      setError(err as Error);
    } finally {
      setStarting(false);
    }
  }, [refresh]);

  return { data, loading, starting, runActive, runMessage, error, refresh, runNow };
}
