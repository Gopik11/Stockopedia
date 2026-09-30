import { useCallback, useEffect, useState } from "react";
import { hiddenGemsApi, type HiddenGemsFilters } from "../api/hiddenGems";
import type { HiddenGemsFacets, HiddenGemsResponse } from "../api/types";

export const SCAN_POLL_INTERVAL_MS = 30_000;

export function useHiddenGems(filters: HiddenGemsFilters) {
  const [data, setData] = useState<HiddenGemsResponse | null>(null);
  const [facets, setFacets] = useState<HiddenGemsFacets | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const filterKey = JSON.stringify(filters);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await hiddenGemsApi.getLatest(JSON.parse(filterKey) as HiddenGemsFilters));
    } catch (err) {
      setError(err as Error);
    } finally {
      setLoading(false);
    }
  }, [filterKey]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  useEffect(() => {
    hiddenGemsApi
      .getFacets()
      .then(setFacets)
      .catch(() => setFacets(null));
  }, [data?.scan_date]);

  // While a scan runs, poll so the new results appear without a reload; the
  // previous complete scan stays on screen until then.
  const runActive = Boolean(data?.run_in_progress);
  useEffect(() => {
    if (!runActive) return;
    const timer = window.setInterval(async () => {
      try {
        setData(await hiddenGemsApi.getLatest(JSON.parse(filterKey) as HiddenGemsFilters));
      } catch {
        // A transient failure (e.g. a backend restart) shouldn't end polling.
      }
    }, SCAN_POLL_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [runActive, filterKey]);

  return { data, facets, loading, error, runActive, refresh };
}
