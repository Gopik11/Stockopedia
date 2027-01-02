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
      // The core report and its optional AI narrative are independent. An AI
      // endpoint/feature-gate failure must never hide an otherwise valid report.
      const [latestResult, historyResult, analysisResult] = await Promise.allSettled([
        reportsApi.getLatest(portfolioId),
        reportsApi.getHistory(portfolioId),
        aiApi.getWeeklyReport(portfolioId),
      ]);
      if (latestResult.status === "fulfilled") setLatest(latestResult.value.report);
      if (historyResult.status === "fulfilled") setHistory(historyResult.value.reports);
      if (analysisResult.status === "fulfilled") setAnalysis(analysisResult.value);
      else setAnalysis(null);

      const coreFailure = [latestResult, historyResult].find((result) => result.status === "rejected");
      if (coreFailure?.status === "rejected") {
        setError(coreFailure.reason instanceof Error ? coreFailure.reason : new Error("Weekly report could not be loaded"));
      }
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
