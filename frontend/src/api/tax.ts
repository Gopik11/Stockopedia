import { apiRequest, downloadFile } from "./client";
import type { RealizedGainsResponse, RecomputeResponse, WashCandidatesResponse } from "./types";

export const taxApi = {
  getRealized: (year?: number, accountId?: number) =>
    apiRequest<RealizedGainsResponse>("/tax/realized", { query: { year, account_id: accountId } }),

  getWashCandidates: (year?: number) =>
    apiRequest<WashCandidatesResponse>("/tax/wash-candidates", { query: { year } }),

  downloadRealizedCsv: (year?: number, accountId?: number) =>
    downloadFile(
      "/tax/realized.csv",
      { year, account_id: accountId },
      year ? `realized-gains-${year}.csv` : "realized-gains.csv",
    ),

  recompute: () => apiRequest<RecomputeResponse>("/tax/recompute", { method: "POST" }),
};
