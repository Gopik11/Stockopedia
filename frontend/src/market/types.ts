/** Mirrors the backend's app.markets.profile.MarketProfile (GET /market). */
export interface MarketProfile {
  code: string;
  name: string;
  brand_name: string;
  currency: string;
  locale: string;
  timezone: string;
  fiscal_year_start_month: number;
  benchmark: { symbol: string; label: string };
  exchanges: string[];
  calendar: string;
  tax_regime: string;
  payments: string;
  features: Record<string, boolean>;
  disclaimer: string;
  // The deployment's own opt-in switches (absent on older servers = off).
  capabilities?: { langgraph: boolean; recommendations: boolean };
  simulated_data?: boolean;
}

/** Same values as the backend's US profile: the default before /market loads
 * (and in tests), so the US product renders exactly as before. */
export const US_MARKET: MarketProfile = {
  code: "US",
  name: "United States",
  brand_name: "StockNova",
  currency: "USD",
  locale: "en-US",
  timezone: "America/New_York",
  fiscal_year_start_month: 1,
  benchmark: { symbol: "SPY", label: "S&P 500 (SPY)" },
  exchanges: ["NYSE", "NASDAQ", "NYSE American"],
  calendar: "XNYS",
  tax_regime: "US",
  payments: "manual",
  features: { research: true, broker_import: true, mutual_funds: false, cas_import: false },
  disclaimer: "Analytics and research scores only — not investment advice.",
};
