import { apiRequest } from "./client";
import type { AttributionResponse } from "./types";

export interface AttributionInput {
  start_prices: Record<string, number>;
  end_prices: Record<string, number>;
  start_weights: Record<string, number>;
  sectors?: Record<string, string>;
  instrument_betas?: Record<string, Record<string, number>>;
  factor_period_returns?: Record<string, number>;
  benchmark_return?: number;
}

export const attributionApi = {
  compute: (input: AttributionInput) =>
    apiRequest<AttributionResponse>("/analytics/attribution", { method: "POST", body: input }),
};
