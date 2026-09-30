import { apiRequest } from "./client";
import type { RunStartedResponse, RunStatusResponse, StockSignalsResponse } from "./types";

export const stockSignalsApi = {
  getLatest: (limit = 100) => apiRequest<StockSignalsResponse>("/stock-signals/latest", { query: { limit } }),
  // Superadmin-only: a run is a platform-wide job, not a per-tenant action.
  run: () => apiRequest<RunStartedResponse>("/stock-signals/run", { method: "POST" }),
  status: () => apiRequest<RunStatusResponse>("/stock-signals/status"),
};
