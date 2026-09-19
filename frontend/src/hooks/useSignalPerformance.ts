import { useCallback, useEffect, useState } from "react";
import { aiApi } from "../api/ai";
import { performanceApi } from "../api/performance";
import type {
  AlphaAnalystResponse,
  AlphaScoreEntry,
  SignalMetricsEntry,
  SignalPerformance,
} from "../api/types";
import { useWebSocketChannel } from "./useWebSocketChannel";

interface PerformanceReadyMessage {
  type: "signal_performance_ready" | "snapshot";
  date?: string | null;
  evaluated_count?: number;
}

export function useSignalPerformance(portfolioId: number | null) {
  const [today, setToday] = useState<SignalPerformance[]>([]);
  const [history, setHistory] = useState<SignalPerformance[]>([]);
  const [metrics, setMetrics] = useState<SignalMetricsEntry[]>([]);
  const [rankings, setRankings] = useState<AlphaScoreEntry[]>([]);
  const [analysis, setAnalysis] = useState<AlphaAnalystResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [runningEvaluation, setRunningEvaluation] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const { latest: wsMessage, connected } = useWebSocketChannel<PerformanceReadyMessage>("/ws/performance", 10);

  const refresh = useCallback(async () => {
    if (portfolioId === null) return;
    setLoading(true);
    setError(null);
    try {
      const [todayResult, historyResult, metricsResult, alphaResult, analysisResult] = await Promise.all([
        performanceApi.getToday(portfolioId),
        performanceApi.getHistory(portfolioId),
        performanceApi.getMetrics(portfolioId),
        performanceApi.getAlpha(portfolioId),
        aiApi.getAlphaAnalyst(portfolioId),
      ]);
      setToday(todayResult.performance);
      setHistory(historyResult.performance);
      setMetrics(metricsResult.metrics);
      setRankings(alphaResult.rankings);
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

  useEffect(() => {
    if (wsMessage?.type === "signal_performance_ready") {
      refresh();
    }
  }, [wsMessage, refresh]);

  const runNow = useCallback(async () => {
    setRunningEvaluation(true);
    setError(null);
    try {
      await performanceApi.runNow();
      await refresh();
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setRunningEvaluation(false);
    }
  }, [refresh]);

  return { today, history, metrics, rankings, analysis, loading, runningEvaluation, error, connected, runNow, refresh };
}
