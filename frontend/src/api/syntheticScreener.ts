import { apiRequest } from "./client";

export interface SyntheticScreenerRow {
  symbol: string;
  name: string;
  sector: string;
  industry: string;
  scenario: string;
  reference_price: number;
  revenue: number | null;
  net_profit: number | null;
  operating_cash_flow: number | null;
  free_cash_flow: number | null;
  debt: number | null;
  equity: number | null;
  disclosure_complete: boolean;
  ratios: Record<string, number | null>;
}
export interface SyntheticScreenerResponse {
  simulated_data: true;
  data_source: "SYNTHETIC";
  total: number;
  companies: SyntheticScreenerRow[];
  metric_units: string;
  valuation_note: string;
}
export interface SyntheticScreenerFilters {
  sector?: string;
  max_pe?: number;
  min_roe?: number;
  min_revenue_growth?: number;
  max_debt_equity?: number;
  min_fcf_yield?: number;
  limit?: number;
}
export function screenSyntheticCompanies(filters: SyntheticScreenerFilters = {}): Promise<SyntheticScreenerResponse> {
  return apiRequest<SyntheticScreenerResponse>("/market/simulated/screener", {
    query: {
      sector: filters.sector,
      max_pe: filters.max_pe,
      min_roe: filters.min_roe,
      min_revenue_growth: filters.min_revenue_growth,
      max_debt_equity: filters.max_debt_equity,
      min_fcf_yield: filters.min_fcf_yield,
      limit: filters.limit,
    },
  });
}
