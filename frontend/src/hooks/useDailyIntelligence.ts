import { useCallback, useEffect, useState } from "react";
import { aiApi } from "../api/ai";
import { intelligenceApi } from "../api/intelligence";
import type { DailyIntelligenceSummaryResponse, Signal } from "../api/types";
import { useWebSocketChannel } from "./useWebSocketChannel";

interface DailySignalsReadyMessage {
  type: "daily_signals_ready" | "snapshot";
  date?: string | null;
  signal_count?: number;
}

export function useDailyIntelligence(portfolioId: number | null) {
  const [signals, setSignals] = useState<Signal[]>([]);
  const [history, setHistory] = useState<Signal[]>([]);
  const [summary, setSummary] = useState<DailyIntelligenceSummaryResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [runningPipeline, setRunningPipeline] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const { latest: wsMessage, connected } = useWebSocketChannel<DailySignalsReadyMessage>("/ws/intelligence", 10);

  const refresh = useCallback(async () => {
    if (portfolioId === null) return;
    setLoading(true);
    setError(null);
    try {
      const [todayResult, historyResult, summaryResult] = await Promise.all([
        intelligenceApi.getToday(portfolioId),
        intelligenceApi.getHistory(portfolioId),
        aiApi.getDailyIntelligence(portfolioId),
      ]);
      setSignals(todayResult.signals);
      setHistory(historyResult.signals);
      setSummary(summaryResult);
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
    if (wsMessage?.type === "daily_signals_ready") {
      refresh();
    }
  }, [wsMessage, refresh]);

  const runNow = useCallback(async () => {
    setRunningPipeline(true);
    setError(null);
    try {
      await intelligenceApi.runNow();
      await refresh();
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setRunningPipeline(false);
    }
  }, [refresh]);

  return { signals, history, summary, loading, runningPipeline, error, connected, runNow, refresh };
}
