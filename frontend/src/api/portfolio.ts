import { apiRequest } from "./client";
import type {
  Account,
  CsvIngestResult,
  PortfolioMarketSummary,
  PortfolioSignalsResponse,
  Position,
  Trade,
  TradeType,
} from "./types";

export interface CreateAccountInput {
  name: string;
  broker?: string;
  base_currency?: string;
  registration_type?: string;
  lot_method?: string;
}

export interface UpdateAccountInput {
  name?: string;
  broker?: string | null;
  base_currency?: string;
  registration_type?: string;
  lot_method?: string;
}

export interface InstrumentHint {
  id: number;
  symbol: string;
  name: string;
  asset_class: string | null;
  sector: string | null;
  currency: string;
  exchange: string | null;
  isin?: string | null;
}

export interface CreateTradeInput {
  account_id: number;
  symbol: string;
  trade_type: TradeType;
  quantity: number;
  price: number;
  fee?: number;
  trade_date: string;
  company_name?: string;
  sector?: string;
  exchange?: string;
  broker?: string;
  isin?: string;
}

/** Partial update — matches backend TradeUpdate. Symbol/account are not editable. */
export interface UpdateTradeInput {
  trade_type?: TradeType;
  quantity?: number;
  price?: number;
  fee?: number;
  trade_date?: string;
  broker?: string | null;
}

export const portfolioApi = {
  listAccounts: () => apiRequest<Account[]>("/portfolio/accounts"),

  createAccount: (input: CreateAccountInput) =>
    apiRequest<Account>("/portfolio/accounts", { method: "POST", body: input }),

  updateAccount: (accountId: number, input: UpdateAccountInput) =>
    apiRequest<Account>(`/portfolio/accounts/${accountId}`, { method: "PUT", body: input }),

  deleteAccount: (accountId: number) =>
    apiRequest<void>(`/portfolio/accounts/${accountId}`, { method: "DELETE" }),

  listPositions: (accountId?: number) =>
    apiRequest<Position[]>("/portfolio/positions", { query: { account_id: accountId } }),

  getSignals: (accountId?: number) =>
    apiRequest<PortfolioSignalsResponse>("/portfolio/signals", { query: { account_id: accountId } }),

  getPositionsSummary: (accountId?: number) =>
    apiRequest<PortfolioMarketSummary>("/portfolio/positions/summary", { query: { account_id: accountId } }),

  listTrades: (accountId?: number) =>
    apiRequest<Trade[]>("/portfolio/trades", { query: { account_id: accountId } }),

  searchInstruments: (q: string, limit = 15) =>
    apiRequest<InstrumentHint[]>("/portfolio/instruments/search", { query: { q, limit } }),

  createTrade: (input: CreateTradeInput) =>
    apiRequest<Trade>("/portfolio/trades", { method: "POST", body: input }),

  updateTrade: (tradeId: number, input: UpdateTradeInput) =>
    apiRequest<Trade>(`/portfolio/trades/${tradeId}`, { method: "PATCH", body: input }),

  deleteTrade: (tradeId: number) =>
    apiRequest<void>(`/portfolio/trades/${tradeId}`, { method: "DELETE" }),

  ingestCsv: (file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    return apiRequest<CsvIngestResult>("/portfolio/ingest/csv", { method: "POST", body: formData });
  },
};
