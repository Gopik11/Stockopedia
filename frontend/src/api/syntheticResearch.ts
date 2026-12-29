import { apiRequest } from "./client";

export interface SyntheticCompany {
  id: string;
  symbol: string;
  name: string;
  sector: string;
  industry: string;
  market_cap_class: string;
  listing_date: string;
  exchange: string;
  trading_status: string;
  scenario: string;
}

export interface SyntheticPrice {
  symbol: string;
  date: string;
  open: number;
  high: number;
  low: number;
  close: number;
  adjusted_close: number;
  volume: number;
}

export interface SyntheticStatement {
  year: number;
  quarter?: number;
  period_type: string;
  basis: string;
  revenue: number | null;
  ebitda: number | null;
  net_profit: number | null;
  eps: number | null;
  total_assets: number | null;
  total_liabilities: number | null;
  equity: number | null;
  debt: number | null;
  operating_cash_flow: number | null;
  free_cash_flow: number | null;
  disclosure_complete: boolean;
}

export interface SyntheticCorporateAction {
  symbol: string;
  action_type: string;
  effective_date: string;
  cash_amount: number | null;
  split_ratio: number | null;
  new_symbol: string | null;
}

export interface SyntheticProfile {
  simulated_data: true;
  data_source: "SYNTHETIC";
  company: SyntheticCompany;
  latest_price: SyntheticPrice | null;
  prices: SyntheticPrice[];
  financials: {
    annual: SyntheticStatement[];
    quarterly: SyntheticStatement[];
  };
  ratios: Record<string, number | null>;
  corporate_actions: SyntheticCorporateAction[];
}

export interface SyntheticSearchResponse {
  simulated_data: true;
  data_source: "SYNTHETIC";
  total: number;
  companies: SyntheticCompany[];
}

export function searchSyntheticCompanies(q = "", limit = 30): Promise<SyntheticSearchResponse> {
  return apiRequest<SyntheticSearchResponse>("/market/simulated/companies", { query: { q, limit } });
}

export function getSyntheticCompany(symbol: string): Promise<SyntheticProfile> {
  return apiRequest<SyntheticProfile>(`/market/simulated/companies/${encodeURIComponent(symbol)}`);
}
