import { apiRequest } from "./client";
import type { ModelPortfolioRequest, ModelPortfolioResponse, SectorListResponse } from "./types";

export const modelPortfolioApi = {
  getSectors: () => apiRequest<SectorListResponse>("/model_portfolio/sectors"),

  build: (input: ModelPortfolioRequest) =>
    apiRequest<ModelPortfolioResponse>("/model_portfolio/build", { method: "POST", body: input }),
};
