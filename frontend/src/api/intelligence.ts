import { apiRequest } from "./client";
import type { HistorySignalsResponse, RunNowResponse, TodaySignalsResponse } from "./types";

export const intelligenceApi = {
  getToday: (portfolioId: number) =>
    apiRequest<TodaySignalsResponse>("/intelligence/today", { query: { portfolio_id: portfolioId } }),

  getHistory: (portfolioId: number, asset?: string, limit?: number) =>
    apiRequest<HistorySignalsResponse>("/intelligence/history", {
      query: { portfolio_id: portfolioId, asset, limit },
    }),

  runNow: () => apiRequest<RunNowResponse>("/intelligence/run_now", { method: "POST" }),
};
