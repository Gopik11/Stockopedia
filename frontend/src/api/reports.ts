import { apiRequest } from "./client";
import type { HistoryReportResponse, LatestReportResponse, RunReportResponse } from "./types";

export const reportsApi = {
  getLatest: (portfolioId: number) =>
    apiRequest<LatestReportResponse>("/reports/latest", { query: { portfolio_id: portfolioId } }),

  getHistory: (portfolioId: number, limit?: number) =>
    apiRequest<HistoryReportResponse>("/reports/history", { query: { portfolio_id: portfolioId, limit } }),

  runNow: () => apiRequest<RunReportResponse>("/reports/run_now", { method: "POST" }),
};
