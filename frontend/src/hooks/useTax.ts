import { useCallback, useState } from "react";
import { taxApi } from "../api/tax";
import type { HarvestCandidatesResponse, RealizedGain, RealizedSummary } from "../api/types";
import { useAsync } from "./useAsync";

export function useRealizedGains(year: number) {
  const { data, loading, error, refetch } = useAsync<RealizedGain[]>(
    () => taxApi.getRealized(year).then((r) => r.realized),
    [year],
  );
  return { realized: data ?? [], loading, error, refetch };
}

export function useWashCandidates(year: number) {
  const { data, loading, error, refetch } = useAsync<RealizedGain[]>(
    () => taxApi.getWashCandidates(year).then((r) => r.candidates),
    [year],
  );
  return { candidates: data ?? [], loading, error, refetch };
}

export function useDownloadRealizedCsv() {
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const download = useCallback(async (year: number) => {
    setDownloading(true);
    setError(null);
    try {
      await taxApi.downloadRealizedCsv(year);
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setDownloading(false);
    }
  }, []);

  return { download, downloading, error };
}

export function useDownloadSchedule112aCsv() {
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const download = useCallback(async (year: number) => {
    setDownloading(true);
    setError(null);
    try {
      await taxApi.downloadSchedule112aCsv(year);
    } catch (err) {
      const e = err instanceof Error ? err : new Error("Download failed");
      setError(e);
      throw e;
    } finally {
      setDownloading(false);
    }
  }, []);
  return { download, downloading, error };
}

export function useRecomputeTax() {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const submit = useCallback(async () => {
    setSubmitting(true);
    setError(null);
    try {
      return await taxApi.recompute();
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setSubmitting(false);
    }
  }, []);

  return { submit, submitting, error };
}

/** Realized P&L for a tax year (default: the current one). */
export function useRealizedSummary(year?: number, accountId?: number) {
  const { data, loading, error, refetch } = useAsync<RealizedSummary>(
    () => taxApi.getRealizedSummary(year, accountId),
    [year, accountId],
  );
  return { summary: data, loading, error, refetch };
}

export function useHarvestCandidates(minLossPct: number, accountId?: number) {
  const { data, loading, error, refetch } = useAsync<HarvestCandidatesResponse>(
    () => taxApi.getHarvestCandidates(accountId, minLossPct),
    [minLossPct, accountId],
  );
  return { harvest: data, loading, error, refetch };
}
