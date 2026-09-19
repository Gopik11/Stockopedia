import { apiRequest } from "./client";
import type { OptimizationConstraintsInput, OptimizationObjective, OptimizationResponse } from "./types";

export interface OptimizationInput {
  returns: Record<string, number[]>;
  objective: OptimizationObjective;
  risk_free_rate?: number;
  sectors?: Record<string, string>;
  regions?: Record<string, string>;
  constraints?: OptimizationConstraintsInput;
}

export const optimizationApi = {
  optimize: (input: OptimizationInput) =>
    apiRequest<OptimizationResponse>("/analytics/optimize", { method: "POST", body: input }),
};
