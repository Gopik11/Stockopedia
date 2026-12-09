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

export type AlertSeverity = "info" | "warning" | "critical";

export interface Alert {
  type: string;
  severity: AlertSeverity;
  message: string;
}

export interface HealthCheckResponse {
  health_score: number | null;
  alerts: Alert[];
}

export interface RunNotificationsResponse {
  new_alerts: Alert[];
}
