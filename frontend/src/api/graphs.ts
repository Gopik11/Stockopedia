import { apiRequest } from "./client";

export interface HoldingsAnalysisResponse {
  symbol: string;
  summary: string;
  badges: { label: string; type: string }[];
  volatility_band: string;
  current_step: string;
  // The stock's own price-behaviour regime (null with under 30 sessions of prices).
  regime_details?: {
    label: string;
    description: string;
    volatility_ratio: number;
    return_20d_pct: number;
    max_drawdown_20d_pct: number;
    volatility_state: string;
    kalman_direction: string;
    sessions_used: number;
  } | null;
}

export interface FocusAnalysisResponse {
  symbol: string;
  narrative: string;
  badges: { label: string; type: string }[];
  confidence?: number;
  limitations?: string[];
  volatility_band?: string;
  regime_details?: {
    label: string;
    description: string;
    volatility_ratio: number;
    return_20d_pct: number;
    max_drawdown_20d_pct: number;
    volatility_state: string;
    kalman_direction: string;
    sessions_used: number;
  } | null;
  portfolio_context?: {
    weight_pct?: number;
    is_held?: boolean;
    positions_count?: number;
    note?: string;
  } | null;
  current_step: string;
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

  /** High-quality multi-factor Focus Analysis (preferred for Daily Intelligence). */
  focusAnalysis: (symbol: string, accountId?: number) =>
    apiRequest<FocusAnalysisResponse>("/ai/graphs/focus-analysis", {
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
