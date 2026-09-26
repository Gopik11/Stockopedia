import { apiRequest } from "./client";
import type {
  AlphaScoresResponse,
  BenchmarkComparisonResponse,
  HistoryPerformanceResponse,
  MetricsHistoryResponse,
  RunEvaluationResponse,
  TodayPerformanceResponse,
} from "./types";

export const performanceApi = {
  getToday: (portfolioId: number) =>
    apiRequest<TodayPerformanceResponse>("/performance/today", { query: { portfolio_id: portfolioId } }),

  getHistory: (portfolioId: number, asset?: string, limit?: number) =>
    apiRequest<HistoryPerformanceResponse>("/performance/history", {
      query: { portfolio_id: portfolioId, asset, limit },
    }),

  getMetrics: (portfolioId: number, asset?: string) =>
    apiRequest<MetricsHistoryResponse>("/performance/metrics", { query: { portfolio_id: portfolioId, asset } }),

  getAlpha: (portfolioId: number) =>
    apiRequest<AlphaScoresResponse>("/performance/alpha", { query: { portfolio_id: portfolioId } }),

  runNow: () => apiRequest<RunEvaluationResponse>("/performance/run_now", { method: "POST" }),

  getBenchmarkComparison: (accountId: number, benchmarkSymbol: string) =>
    apiRequest<BenchmarkComparisonResponse>(`/performance/benchmark/${accountId}`, {
      query: { benchmark_symbol: benchmarkSymbol },
    }),
};
