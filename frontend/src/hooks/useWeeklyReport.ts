import { useCallback, useEffect, useState } from "react";
import { aiApi } from "../api/ai";
import { reportsApi } from "../api/reports";
import type { WeeklyAnalystResponse, WeeklyReportRead } from "../api/types";
import { useWebSocketChannel } from "./useWebSocketChannel";

interface WeeklyReportReadyMessage {
  type: "weekly_report_ready" | "snapshot";
  generated_count?: number;
}

export function useWeeklyReport(portfolioId: number | null) {
  const [latest, setLatest] = useState<WeeklyReportRead | null>(null);
  const [history, setHistory] = useState<WeeklyReportRead[]>([]);
  const [analysis, setAnalysis] = useState<WeeklyAnalystResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [runningReport, setRunningReport] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const { latest: wsMessage, connected } = useWebSocketChannel<WeeklyReportReadyMessage>("/ws/reports", 10);

  const refresh = useCallback(async () => {
    if (portfolioId === null) return;
    setLoading(true);
    setError(null);
    try {
      const [latestResult, historyResult, analysisResult] = await Promise.all([
        reportsApi.getLatest(portfolioId),
        reportsApi.getHistory(portfolioId),
        aiApi.getWeeklyReport(portfolioId),
      ]);
      setLatest(latestResult.report);
      setHistory(historyResult.reports);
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
    if (wsMessage?.type === "weekly_report_ready") {
      refresh();
    }
  }, [wsMessage, refresh]);

  const runNow = useCallback(async () => {
    setRunningReport(true);
    setError(null);
    try {
      await reportsApi.runNow();
      await refresh();
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setRunningReport(false);
    }
  }, [refresh]);

  return { latest, history, analysis, loading, runningReport, error, connected, runNow, refresh };
}
