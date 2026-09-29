import { apiRequest } from "./client";
import type { RunStartedResponse, StockSignalsResponse } from "./types";

export const stockSignalsApi = {
  getLatest: (limit = 100) => apiRequest<StockSignalsResponse>("/stock-signals/latest", { query: { limit } }),
  run: () => apiRequest<RunStartedResponse>("/stock-signals/run", { method: "POST" }),
};
