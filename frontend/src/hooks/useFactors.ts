import { useCallback, useState } from "react";
import { factorsApi, type FactorExposureInput } from "../api/factors";
import type { FactorExposureResponse } from "../api/types";

export function useFactorExposure() {
  const [data, setData] = useState<FactorExposureResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const compute = useCallback(async (input: FactorExposureInput) => {
    setLoading(true);
    setError(null);
    try {
      const result = await factorsApi.computeExposure(input);
      setData(result);
      return result;
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  return { data, loading, error, compute };
}
