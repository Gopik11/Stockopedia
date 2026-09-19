// Named `portfolioOptimization.ts`, not `optimization.ts` — that name is already
// Phase 2's stateless `/analytics/optimize` client (see api/optimization.ts).
import { apiRequest } from "./client";
import type {
  HistoryOptimizationResponse,
  LatestOptimizationResponse,
  OptimizationMethod,
  OptimizationResultRead,
  PortfolioOptimizationConstraints,
} from "./types";

export interface RunPortfolioOptimizationInput {
  portfolio_id: number;
  method?: OptimizationMethod;
  constraints?: PortfolioOptimizationConstraints;
}

export const portfolioOptimizationApi = {
  run: (input: RunPortfolioOptimizationInput) =>
    apiRequest<OptimizationResultRead>("/optimization/run", { method: "POST", body: input }),

  getLatest: (portfolioId: number) =>
    apiRequest<LatestOptimizationResponse>("/optimization/latest", { query: { portfolio_id: portfolioId } }),

  getHistory: (portfolioId: number, limit?: number) =>
    apiRequest<HistoryOptimizationResponse>("/optimization/history", { query: { portfolio_id: portfolioId, limit } }),
};
