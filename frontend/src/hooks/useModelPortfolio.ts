import { useCallback, useEffect, useState } from "react";
import { ApiError } from "../api/client";
import { modelPortfolioApi } from "../api/modelPortfolio";
import type { InvestorProfile, ModelPortfolioRequest, ModelPortfolioResponse, SectorListResponse } from "../api/types";
import { useAsync } from "./useAsync";

export function useModelPortfolioSectors() {
  const { data, loading, error } = useAsync<SectorListResponse>(() => modelPortfolioApi.getSectors(), []);
  return { sectors: data?.sectors ?? [], loading, error };
}

export function useSavedInvestorProfile() {
  const [profile, setProfile] = useState<InvestorProfile | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    modelPortfolioApi
      .getProfile()
      .then(setProfile)
      .catch((err) => {
        // 404 just means no profile has been saved yet; anything else fails
        // open (form just falls back to its own defaults) since this is a
        // convenience prefill, not a page the user is blocked on.
        if (err instanceof ApiError && err.status === 404) return;
        console.error("Failed to load saved investor profile:", err);
      })
      .finally(() => setLoading(false));
  }, []);

  return { profile, loading };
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
