import { apiRequest, downloadFile } from "./client";
import type {
  HarvestCandidatesResponse,
  RealizedGainsResponse,
  RealizedSummary,
  RecomputeResponse,
  WashCandidatesResponse,
} from "./types";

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

  downloadSchedule112aCsv: (year?: number, accountId?: number) =>
    downloadFile(
      "/tax/schedule-112a.csv",
      { year, account_id: accountId },
      year ? `schedule-112a-FY${year}.csv` : "schedule-112a.csv",
    ),

  recompute: () => apiRequest<RecomputeResponse>("/tax/recompute", { method: "POST" }),

  getRealizedSummary: (year?: number, accountId?: number) =>
    apiRequest<RealizedSummary>("/tax/realized-summary", { query: { year, account_id: accountId } }),

  getHarvestCandidates: (accountId?: number, minLossPct?: number) =>
    apiRequest<HarvestCandidatesResponse>("/tax/harvest-candidates", {
      query: { account_id: accountId, min_loss_pct: minLossPct },
    }),
};
