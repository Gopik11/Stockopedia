import { useCallback, useEffect, useState } from "react";
import { ApiError } from "../../api/client";
import { hiddenGemsApi } from "../../api/hiddenGems";
import type { HiddenGemsScanStatus } from "../../api/types";
import { Button } from "../ui/Button";
import { Card } from "../ui/Card";
import { ErrorBanner } from "../ui/ErrorBanner";
import { formatNumber } from "../../market/format";

export const STATUS_POLL_INTERVAL_MS = 30_000;

/** Superadmin-only control for the platform-wide Hidden Gems scan. */
export function HiddenGemsRunCard() {
  const [status, setStatus] = useState<HiddenGemsScanStatus | null>(null);
  const [starting, setStarting] = useState(false);
  // POST /run returns before the background task takes the run lock, so keep
  // polling after a start until a later poll reports the scan finished.
  const [watchingRun, setWatchingRun] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setStatus(await hiddenGemsApi.status());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load Hidden Gems status");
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
        const latest = await hiddenGemsApi.status();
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
      await hiddenGemsApi.run();
      setWatchingRun(true);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not start a scan");
    } finally {
      setStarting(false);
    }
  }

  const blocked = Boolean(status?.stock_signals_running) && !runActive;

  return (
    <Card title="Hidden Gems">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="text-sm text-slate-600">
          {status?.last_scan_date ? (
            <p>
              Last scan {status.last_scan_date} ({status.last_scan_status}) ·{" "}
              {formatNumber(status.universe_size)} scanned, {status.finalists} finalists
            </p>
          ) : (
            <p>No scans yet.</p>
          )}
          <p className="mt-1 text-xs text-slate-400">
            Runs automatically every Saturday. A manual scan covers ~3,500 US stocks and takes roughly 2-3 hours.
            {blocked && " A Stock Signals run is in progress; start the scan after it finishes."}
          </p>
        </div>
        <Button variant="secondary" onClick={runNow} disabled={starting || runActive || blocked}>
          {runActive ? "Scan in progress…" : starting ? "Starting…" : "Run now"}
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
