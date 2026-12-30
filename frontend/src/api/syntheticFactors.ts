import { apiRequest } from "./client";

export type SyntheticFactorName = "value" | "quality" | "growth" | "financial_strength" | "cash_generation";
export type SyntheticFactorWeights = Record<SyntheticFactorName, number>;
export interface SyntheticFactorMetricEvidence {
  metric: string; value: number | null; higher_is_better: boolean;
  peer_percentile: number | null; availability: "available" | "unavailable"; peer_count: number;
}
export interface SyntheticFactorEvidence {
  evidence_version: number; data_source: "SYNTHETIC"; simulated_data: true;
  financial_year: number | null; disclosure_complete: boolean;
  factor_details: Record<SyntheticFactorName, { factor_score: number | null; metrics: SyntheticFactorMetricEvidence[] }>;
  unavailable_metrics: string[]; risk_flags: string[]; limitations: string[];
}
export interface SyntheticFactorRow {
  symbol: string; name: string; sector: string; industry: string; scenario: string;
  reference_price: number; financials: Record<string, number | null>;
  ratios: Record<string, number | null>;
  factor_scores: Record<SyntheticFactorName, number | null>;
  factor_coverage: number; overall_score: number | null; rank: number | null;
  factor_evidence: SyntheticFactorEvidence;
}
export interface SyntheticFactorResponse {
  simulated_data: true; data_source: "SYNTHETIC"; method: string;
  factor_weight_schema_version: number; factor_weights: SyntheticFactorWeights;
  total: number; companies: SyntheticFactorRow[]; warning: string;
}
const queryWeights = (weights: SyntheticFactorWeights) => ({
  value_weight: weights.value, quality_weight: weights.quality, growth_weight: weights.growth,
  financial_strength_weight: weights.financial_strength, cash_generation_weight: weights.cash_generation,
});
export function getSyntheticFactorRankings(weights: SyntheticFactorWeights, limit = 500) {
  return apiRequest<SyntheticFactorResponse>("/market/simulated/factor-rankings", { query: { limit, ...queryWeights(weights) } });
}
export function compareSyntheticCompanies(symbols: string[], weights: SyntheticFactorWeights) {
  return apiRequest<SyntheticFactorResponse>("/market/simulated/compare", { query: { symbols: symbols.join(","), ...queryWeights(weights) } });
}
