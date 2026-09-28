import { useCallback, useEffect, useState } from "react";
import { backtestingApi } from "../api/backtesting";
import type { BacktestResult } from "../api/types";

export function useBacktest() {
  const [results, setResults] = useState<BacktestResult[]>([]);
  const [loading, setLoading] = useState(false);
  const [runningBacktest, setRunningBacktest] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await backtestingApi.getResults();
      setResults(result.results);
    } catch (err) {
      setError(err as Error);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const runBacktest = useCallback(async (symbols: string[], feeBps?: number, slippageBps?: number) => {
    if (symbols.length === 0) return;
    setRunningBacktest(true);
    setError(null);
    try {
      const result = await backtestingApi.run({
        symbols: symbols.slice(0, 5),
        fee_bps: feeBps,
        slippage_bps: slippageBps,
      });
      setResults(result.results);
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setRunningBacktest(false);
    }
  }, []);

  return { results, loading, runningBacktest, error, runBacktest, refresh };
}
