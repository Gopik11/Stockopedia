import { useCallback, useEffect, useState } from "react";
import { stockSignalsApi } from "../api/stockSignals";
import type { StockSignalsResponse } from "../api/types";

export function useStockSignals() {
  const [data, setData] = useState<StockSignalsResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [starting, setStarting] = useState(false);
  const [runMessage, setRunMessage] = useState<string | null>(null);
  const [error, setError] = useState<Error | null>(null);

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

  const runNow = useCallback(async () => {
    setStarting(true);
    setError(null);
    try {
      const result = await stockSignalsApi.run();
      setRunMessage(result.message);
      await refresh();
    } catch (err) {
      setError(err as Error);
    } finally {
      setStarting(false);
    }
  }, [refresh]);

  return { data, loading, starting, runMessage, error, refresh, runNow };
}
