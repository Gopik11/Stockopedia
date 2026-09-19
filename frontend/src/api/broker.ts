import { apiRequest } from "./client";
import type {
  BrokerConnectResponse,
  BrokerCredentialsInput,
  SyncPositionsResult,
  SyncTradesResult,
} from "./types";

export const brokerApi = {
  connect: (accountId: number, credentials: BrokerCredentialsInput) =>
    apiRequest<BrokerConnectResponse>("/broker/connect", {
      method: "POST",
      body: { account_id: accountId, credentials },
    }),

  syncPositions: (accountId: number, credentials?: BrokerCredentialsInput) =>
    apiRequest<SyncPositionsResult>("/broker/sync_positions", {
      method: "POST",
      body: { account_id: accountId, credentials },
    }),

  syncTrades: (accountId: number, credentials?: BrokerCredentialsInput) =>
    apiRequest<SyncTradesResult>("/broker/sync_trades", {
      method: "POST",
      body: { account_id: accountId, credentials },
    }),
};
