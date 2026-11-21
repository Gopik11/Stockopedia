import { useCallback, useEffect, useState } from "react";
import { liveDataApi } from "../api/liveData";
import type { IngestOutcome, RunIngestionInput, TickerStatus } from "../api/types";

export function useLiveData() {
  const [tickers, setTickers] = useState<TickerStatus[]>([]);
  const [loading, setLoading] = useState(false);
  const [runningIngestion, setRunningIngestion] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await liveDataApi.getStatus();
      setTickers(result.tickers);
    } catch (err) {
      setError(err as Error);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const [results, setResults] = useState<IngestOutcome[]>([]);

  const runIngestion = useCallback(async (input?: RunIngestionInput) => {
    setRunningIngestion(true);
    setError(null);
    try {
      const result = await liveDataApi.runIngestion(input);
      setTickers(result.tickers);
      setResults(result.results ?? []);
      return result;
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setRunningIngestion(false);
    }
  }, []);

  return { tickers, loading, runningIngestion, error, runIngestion, refresh, results };
}
