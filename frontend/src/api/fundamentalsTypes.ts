export interface DividendPayment {
  date: string;
  amount: number;
}

export interface SplitEvent {
  date: string;
  /** Shares after / shares before (e.g. 4 for a 4-for-1 split). */
  ratio: number;
}

export interface FundamentalsResponse {
  symbol: string;
  market_cap: number | null;
  enterprise_value?: number | null;
  trailing_pe: number | null;
  forward_pe?: number | null;
  peg_ratio?: number | null;
  price_to_book: number | null;
  price_to_sales?: number | null;
  ev_to_ebitda?: number | null;
  trailing_eps: number | null;
  book_value?: number | null;
  roe?: number | null;
  roa?: number | null;
  profit_margin?: number | null;
  operating_margin?: number | null;
  gross_margin?: number | null;
  revenue_growth?: number | null;
  earnings_growth?: number | null;
  free_cash_flow?: number | null;
  debt_to_equity?: number | null;
  current_ratio?: number | null;
  quick_ratio?: number | null;
  total_cash?: number | null;
  total_debt?: number | null;
  beta?: number | null;
  shares_outstanding?: number | null;
  float_shares?: number | null;
  institutional_pct?: number | null;
  insider_pct?: number | null;
  dividend_yield_pct: number | null;
  dividend_rate?: number | null;
  payout_ratio?: number | null;
  five_year_avg_dividend_yield?: number | null;
  ex_dividend_date?: string | null;
  last_split_factor?: string | null;
  last_split_date?: string | null;
  recent_dividends?: DividendPayment[];
  recent_splits?: SplitEvent[];
  source: string;
}
