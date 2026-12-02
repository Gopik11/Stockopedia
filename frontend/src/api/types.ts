export type TradeType = "BUY" | "SELL";

export interface Instrument {
  id: number;
  symbol: string;
  name: string;
  asset_class: string | null;
  sector: string | null;
  currency: string;
  exchange: string | null;
  isin?: string | null;
}

export type RegistrationType =
  | "taxable"
  | "ira_traditional"
  | "ira_roth"
  | "401k"
  | "other"
  // India (individual demat = "taxable")
  | "joint"
  | "huf"
  | "nri_nre"
  | "nri_nro";
export type LotMethod = "fifo" | "spec_id";

export interface Account {
  id: number;
  org_id: string;
  name: string;
  broker: string | null;
  base_currency: string;
  registration_type: RegistrationType;
  lot_method: LotMethod;
  created_at: string;
}

export interface Position {
  id: number;
  account_id: number;
  instrument: Instrument;
  quantity: number;
  avg_cost: number;
  opened_at: string;
  updated_at: string;
}

export interface PositionMarketData {
  id: number;
  symbol: string;
  name: string;
  sector?: string | null;
  exchange?: string | null;
  quantity: number;
  avg_cost: number;
  invested_value: number;
  has_price_data: boolean;
  last_price: number | null;
  previous_close: number | null;
  price_as_of: string | null;
  current_value: number;
  unrealized_pnl: number | null;
  unrealized_pnl_pct: number | null;
  day_change_pct: number | null;
  day_pnl: number | null;
}

export interface PortfolioMarketSummary {
  invested_value: number;
  current_value: number;
  unrealized_pnl: number;
  unrealized_pnl_pct: number;
  day_pnl: number;
  day_pnl_pct: number;
  positions: PositionMarketData[];
  as_of: string | null;
}

export interface Trade {
  id: number;
  account_id: number;
  instrument: Instrument;
  trade_type: TradeType;
  quantity: number;
  price: number;
  fee: number;
  trade_date: string;
  broker?: string | null;
  created_at: string;
}

export interface CsvIngestRowError {
  row_number: number;
  error: string;
}

export interface CsvIngestResult {
  total_rows: number;
  successful: number;
  failed: number;
  errors: CsvIngestRowError[];
  accounts_created?: string[];
}

export interface PriceResponse {
  symbol: string;
  price: number;
  currency: string;
  as_of: string;
  source: string;
}

export interface FxRateResponse {
  base: string;
  quote: string;
  rate: number;
  as_of: string;
  source: string;
}

export interface SectorResponse {
  symbol: string;
  sector: string | null;
  asset_class: string | null;
  source: string;
}

export interface NewsItem {
  id: string;
  title: string;
  summary: string | null;
  publisher: string | null;
  url: string;
  published_at: string | null;
}

export interface NewsResponse {
  symbol: string;
  items: NewsItem[];
  source: string;
}

export interface DividendPayment {
  date: string;
  amount: number;
}

export interface SplitEvent {
  date: string;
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

export interface VolatilityResponse {
  volatility: number;
  annualized: boolean;
}

export interface DrawdownResponse {
  max_drawdown: number;
  drawdown_series: number[];
  peak_index: number;
  trough_index: number;
}
