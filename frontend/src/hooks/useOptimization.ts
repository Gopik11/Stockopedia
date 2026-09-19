import { useCallback, useState } from "react";
import { optimizationApi, type OptimizationInput } from "../api/optimization";
import type { OptimizationResponse } from "../api/types";

export function useOptimization() {
  const [data, setData] = useState<OptimizationResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const optimize = useCallback(async (input: OptimizationInput) => {
    setLoading(true);
    setError(null);
    try {
      const result = await optimizationApi.optimize(input);
      setData(result);
      return result;
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  return { data, loading, error, optimize };
}
