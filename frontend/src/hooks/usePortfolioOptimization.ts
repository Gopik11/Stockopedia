import { useCallback, useEffect, useState } from "react";
import { aiApi } from "../api/ai";
import { portfolioOptimizationApi } from "../api/portfolioOptimization";
import { getActiveMarket } from "../market/format";
import type {
  AllocationAnalystResponse,
  OptimizationMethod,
  OptimizationResultRead,
  PortfolioOptimizationConstraints,
} from "../api/types";

export function usePortfolioOptimization(portfolioId: number | null) {
  const [latest, setLatest] = useState<OptimizationResultRead | null>(null);
  const [history, setHistory] = useState<OptimizationResultRead[]>([]);
  const [analysis, setAnalysis] = useState<AllocationAnalystResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [runningOptimization, setRunningOptimization] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const refresh = useCallback(async () => {
    if (portfolioId === null) return;
    setLoading(true);
    setError(null);
    try {
      const [latestResult, historyResult, analysisResult] = await Promise.all([
        portfolioOptimizationApi.getLatest(portfolioId),
        portfolioOptimizationApi.getHistory(portfolioId),
        // AI allocation commentary is research: skipped on markets without it.
        getActiveMarket().features.research ? aiApi.getAllocationAnalyst(portfolioId) : Promise.resolve(null),
      ]);
      setLatest(latestResult.result);
      setHistory(historyResult.results);
      setAnalysis(analysisResult);
    } catch (err) {
      setError(err as Error);
    } finally {
      setLoading(false);
    }
  }, [portfolioId]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const runOptimization = useCallback(
    async (method: OptimizationMethod, constraints?: PortfolioOptimizationConstraints) => {
      if (portfolioId === null) return;
      setRunningOptimization(true);
      setError(null);
      try {
        await portfolioOptimizationApi.run({ portfolio_id: portfolioId, method, constraints });
        await refresh();
      } catch (err) {
        setError(err as Error);
        throw err;
      } finally {
        setRunningOptimization(false);
      }
    },
    [portfolioId, refresh],
  );

  return { latest, history, analysis, loading, runningOptimization, error, runOptimization, refresh };
}
