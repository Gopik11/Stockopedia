import { useCallback, useState } from "react";
import { performanceApi } from "../api/performance";
import type { BenchmarkComparisonResponse } from "../api/types";

export function useBenchmarkComparison() {
  const [data, setData] = useState<BenchmarkComparisonResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const compare = useCallback(async (accountId: number, benchmarkSymbol: string) => {
    setLoading(true);
    setError(null);
    try {
      const result = await performanceApi.getBenchmarkComparison(accountId, benchmarkSymbol);
      setData(result);
      return result;
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  return { data, loading, error, compare };
}
