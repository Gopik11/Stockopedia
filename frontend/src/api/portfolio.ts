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

export interface CreateTradeInput {
  account_id: number;
  symbol: string;
  trade_type: TradeType;
  quantity: number;
  price: number;
  fee?: number;
  trade_date: string;
  // Optional details: fill in the instrument (name/sector/exchange) and
  // record the broker; on India the exchange picks NSE: or BSE:.
  company_name?: string;
  sector?: string;
  exchange?: string;
  broker?: string;
}

export const portfolioApi = {
  listAccounts: () => apiRequest<Account[]>("/portfolio/accounts"),

  createAccount: (input: CreateAccountInput) =>
    apiRequest<Account>("/portfolio/accounts", { method: "POST", body: input }),

  listPositions: (accountId?: number) =>
    apiRequest<Position[]>("/portfolio/positions", { query: { account_id: accountId } }),

  getSignals: (accountId?: number) =>
    apiRequest<PortfolioSignalsResponse>("/portfolio/signals", { query: { account_id: accountId } }),

  getPositionsSummary: (accountId?: number) =>
    apiRequest<PortfolioMarketSummary>("/portfolio/positions/summary", { query: { account_id: accountId } }),

  listTrades: (accountId?: number) =>
    apiRequest<Trade[]>("/portfolio/trades", { query: { account_id: accountId } }),

  createTrade: (input: CreateTradeInput) =>
    apiRequest<Trade>("/portfolio/trades", { method: "POST", body: input }),

  ingestCsv: (file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    return apiRequest<CsvIngestResult>("/portfolio/ingest/csv", { method: "POST", body: formData });
  },
};
