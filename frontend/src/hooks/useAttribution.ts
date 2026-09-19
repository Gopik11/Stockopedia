import { useCallback, useState } from "react";
import { attributionApi, type AttributionInput } from "../api/attribution";
import type { AttributionResponse } from "../api/types";

export function useAttribution() {
  const [data, setData] = useState<AttributionResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const compute = useCallback(async (input: AttributionInput) => {
    setLoading(true);
    setError(null);
    try {
      const result = await attributionApi.compute(input);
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
