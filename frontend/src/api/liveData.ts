import { apiRequest } from "./client";
import type { LiveDataStatusResponse, RunIngestionInput } from "./types";

export const liveDataApi = {
  getStatus: () => apiRequest<LiveDataStatusResponse>("/live_data/status"),

  runIngestion: (input: RunIngestionInput = {}) =>
    apiRequest<LiveDataStatusResponse>("/live_data/run_ingestion", { method: "POST", body: input }),
};
