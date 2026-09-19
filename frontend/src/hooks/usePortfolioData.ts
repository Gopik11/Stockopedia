import { useCallback, useEffect, useState } from "react";
import { predictiveApi } from "../api/predictive";
import type { PortfolioDataResponse } from "../api/types";

export function usePortfolioData(accountId: number | null) {
  const [portfolioData, setPortfolioData] = useState<PortfolioDataResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const refresh = useCallback(async () => {
    if (accountId === null) {
      setPortfolioData(null);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      setPortfolioData(await predictiveApi.portfolioData(accountId));
    } catch (err) {
      setError(err as Error);
    } finally {
      setLoading(false);
    }
  }, [accountId]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { portfolioData, loading, error, refresh };
}
