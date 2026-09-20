import { apiRequest } from "./client";
import type {
  AllocationAnalystResponse,
  AlphaAnalystResponse,
  CompanySynopsisResponse,
  DailyBriefingResponse,
  DailyIntelligenceSummaryResponse,
  LiveMonitorResponse,
  PredictiveInsightsResponse,
  SummaryResponse,
  WeeklyAnalystResponse,
} from "./types";

export interface BetaDriftWarningInput {
  symbol: string;
  factor: string;
  drift_score: number;
}

export interface CorrelationSpikeWarningInput {
  symbol_a: string;
  symbol_b: string;
}

export interface PredictiveInsightsInput {
  volatility_spike_warning?: boolean;
  volatility_spike_message?: string | null;
  regime_label?: string | null;
  beta_drift_warnings?: BetaDriftWarningInput[];
  correlation_spike_warnings?: CorrelationSpikeWarningInput[];
  probability_up?: number;
  probability_down?: number;
  expected_drawdown?: number;
  concentrated_symbol?: string;
  concentrated_weight?: number;
}

export interface DailyBriefingInput {
  account_id: number;
  factor_exposures?: Record<string, number>;
  previous_factor_exposures?: Record<string, number>;
  volatility?: number;
  previous_volatility?: number;
  max_drawdown?: number;
  attribution_return?: number;
  top_contributors?: Record<string, number>;
  optimization_suggestion?: Record<string, number>;
  alerts?: string[];
}

export const aiApi = {
  summarizeAccount: (accountId: number) =>
    apiRequest<SummaryResponse>(`/ai/summary/${accountId}`, { method: "POST" }),

  dailyBriefing: (input: DailyBriefingInput) =>
    apiRequest<DailyBriefingResponse>("/ai/daily_briefing", { method: "POST", body: input }),

  getLiveMonitor: () => apiRequest<LiveMonitorResponse>("/ai/live_monitor"),

  predictiveInsights: (input: PredictiveInsightsInput) =>
    apiRequest<PredictiveInsightsResponse>("/ai/predictive_insights", { method: "POST", body: input }),

  getDailyIntelligence: (portfolioId: number) =>
    apiRequest<DailyIntelligenceSummaryResponse>("/ai/daily_intelligence", {
      query: { portfolio_id: portfolioId },
    }),

  getAlphaAnalyst: (portfolioId: number) =>
    apiRequest<AlphaAnalystResponse>("/ai/alpha_analyst", { query: { portfolio_id: portfolioId } }),

  getWeeklyReport: (portfolioId: number) =>
    apiRequest<WeeklyAnalystResponse>("/ai/weekly_report", { query: { portfolio_id: portfolioId } }),

  getAllocationAnalyst: (portfolioId: number) =>
    apiRequest<AllocationAnalystResponse>("/ai/allocation_analyst", { query: { portfolio_id: portfolioId } }),

  getCompanySynopsis: (symbol: string) =>
    apiRequest<CompanySynopsisResponse>(`/ai/company_synopsis/${symbol}`),
};
