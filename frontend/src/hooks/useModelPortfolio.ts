import { useCallback, useState } from "react";
import { modelPortfolioApi } from "../api/modelPortfolio";
import type { ModelPortfolioRequest, ModelPortfolioResponse, SectorListResponse } from "../api/types";
import { useAsync } from "./useAsync";

export function useModelPortfolioSectors() {
  const { data, loading, error } = useAsync<SectorListResponse>(() => modelPortfolioApi.getSectors(), []);
  return { sectors: data?.sectors ?? [], loading, error };
}

export function useModelPortfolioBuilder() {
  const [data, setData] = useState<ModelPortfolioResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const build = useCallback(async (input: ModelPortfolioRequest) => {
    setLoading(true);
    setError(null);
    try {
      const result = await modelPortfolioApi.build(input);
      setData(result);
      return result;
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  return { data, loading, error, build };
}
