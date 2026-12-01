export type {
  DividendPayment,
  SplitEvent,
  FundamentalsResponse,
} from "./fundamentalsTypes";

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
  | "joint"
  | "huf"
  | "nri_nre"
  | "nri_nro";
export type LotMethod = "fifo" | "spec_id";

// NOTE: Full types.ts body must match main. This file was truncated during an
// automated edit; restore from main and keep the fundamentalsTypes re-export.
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
