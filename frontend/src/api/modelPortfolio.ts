import { apiRequest } from "./client";
import type { InvestorProfile, ModelPortfolioRequest, ModelPortfolioResponse, SectorListResponse } from "./types";

export const modelPortfolioApi = {
  getSectors: () => apiRequest<SectorListResponse>("/model_portfolio/sectors"),

  build: (input: ModelPortfolioRequest) =>
    apiRequest<ModelPortfolioResponse>("/model_portfolio/build", { method: "POST", body: input }),

  // 404 means no profile has been saved yet — not an error, see callers.
  getProfile: () => apiRequest<InvestorProfile>("/model_portfolio/profile"),
};
