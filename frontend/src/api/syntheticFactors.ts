import { apiRequest } from "./client";

export type SyntheticFactorName =
  | "value" | "quality" | "growth" | "financial_strength" | "cash_generation";

export interface SyntheticFactorRow {
  symbol: string;
  name: string;
  sector: string;
  industry: string;
  scenario: string;
  disclosure_complete: boolean;
  reference_price: number;
  ratios: Record<string, number | null>;
  financials: Record<string, number | null>;
  factor_scores: Record<SyntheticFactorName, number | null>;
  factor_coverage: number;
  overall_score: number | null;
  rank: number | null;
  factor_explanations: Record<SyntheticFactorName, string>;
}
export interface SyntheticFactorRankingResponse {
  simulated_data: true;
  data_source: "SYNTHETIC";
  method: string;
  minimum_factor_coverage: number;
  factor_definitions: Record<SyntheticFactorName, Record<string, boolean>>;
  total: number;
  companies: SyntheticFactorRow[];
  warning: string;
}
export interface SyntheticComparisonResponse {
  simulated_data: true;
  data_source: "SYNTHETIC";
  companies: SyntheticFactorRow[];
  method: string;
}
export function getSyntheticFactorRankings(limit = 500): Promise<SyntheticFactorRankingResponse> {
  return apiRequest<SyntheticFactorRankingResponse>("/market/simulated/factor-rankings", { query: { limit } });
}
export function compareSyntheticCompanies(symbols: string[]): Promise<SyntheticComparisonResponse> {
  return apiRequest<SyntheticComparisonResponse>("/market/simulated/compare", { query: { symbols: symbols.join(",") } });
}
