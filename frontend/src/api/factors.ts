import { apiRequest } from "./client";
import type { FactorExposureResponse } from "./types";

export interface FactorExposureInput {
  instrument_returns: Record<string, number[]>;
  weights: Record<string, number>;
  factor_names?: string[];
  method?: "ols" | "ridge";
  ridge_alpha?: number;
  seed?: number;
}

export const factorsApi = {
  computeExposure: (input: FactorExposureInput) =>
    apiRequest<FactorExposureResponse>("/analytics/factors", { method: "POST", body: input }),
};
