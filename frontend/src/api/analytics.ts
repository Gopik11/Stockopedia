import { apiRequest } from "./client";
import type { CorrelationResponse, DrawdownResponse, VolatilityResponse } from "./types";

export const analyticsApi = {
  volatility: (prices: number[], annualize = true, periodsPerYear = 252) =>
    apiRequest<VolatilityResponse>("/analytics/volatility", {
      method: "POST",
      body: { prices, annualize, periods_per_year: periodsPerYear },
    }),

  drawdown: (prices: number[]) =>
    apiRequest<DrawdownResponse>("/analytics/drawdown", { method: "POST", body: { prices } }),

  correlation: (returns: Record<string, number[]>) =>
    apiRequest<CorrelationResponse>("/analytics/correlation", { method: "POST", body: { returns } }),
};
