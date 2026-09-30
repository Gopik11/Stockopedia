import { apiRequest } from "./client";
import type { HiddenGemsFacets, HiddenGemsResponse, HiddenGemsScanStatus, RunStartedResponse } from "./types";

/** Every filter the backend accepts on GET /hidden-gems/latest. */
export interface HiddenGemsFilters {
  sector?: string;
  industry?: string;
  cap?: string;
  min_score?: number;
  min_F?: number;
  min_R?: number;
  improving_sentiment?: boolean;
  sort?: string;
}

export const hiddenGemsApi = {
  getLatest: (filters: HiddenGemsFilters = {}) =>
    apiRequest<HiddenGemsResponse>("/hidden-gems/latest", {
      query: {
        ...filters,
        improving_sentiment: filters.improving_sentiment ? "true" : undefined,
      },
    }),
  getFacets: () => apiRequest<HiddenGemsFacets>("/hidden-gems/facets"),
  // Superadmin-only: a scan is a platform-wide job, not a per-tenant action.
  run: () => apiRequest<RunStartedResponse>("/hidden-gems/run", { method: "POST" }),
  status: () => apiRequest<HiddenGemsScanStatus>("/hidden-gems/status"),
};
