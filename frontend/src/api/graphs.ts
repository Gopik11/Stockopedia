import { apiRequest } from "./client";

export interface HoldingsAnalysisResponse {
  symbol: string;
  summary: string;
  badges: { label: string; type: string }[];
  volatility_band: string;
  current_step: string;
  regime_details?: Record<string, unknown>;
}

export interface HiddenGemsResponse {
  ranked_results: {
    symbol: string;
    name?: string;
    sector?: string;
    score: number;
    label?: string;
    rank?: number;
    key_drivers?: string[];
  }[];
  explanations: string[];
  current_step: string;
}

export interface WeeklyReportResponse {
  account_id: number;
  narrative: string;
  portfolio_metrics?: Record<string, unknown>;
  current_step: string;
}

export const graphsApi = {
  holdingsAnalysis: (symbol: string, accountId?: number) =>
    apiRequest<HoldingsAnalysisResponse>("/ai/graphs/holdings-analysis", {
      method: "POST",
      body: { symbol, account_id: accountId },
    }),

  hiddenGems: (filters?: Record<string, unknown>) =>
    apiRequest<HiddenGemsResponse>("/ai/graphs/hidden-gems", {
      method: "POST",
      body: { filters },
    }),

  weeklyReport: (accountId: number) =>
    apiRequest<WeeklyReportResponse>("/ai/graphs/weekly-report", {
      method: "POST",
      body: { account_id: accountId },
    }),
};
