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
