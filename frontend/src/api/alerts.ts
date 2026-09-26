import { apiRequest } from "./client";
import type { HealthCheckResponse, RunNotificationsResponse } from "./types";

export interface HealthCheckInput {
  weights: Record<string, number>;
  prices?: number[];
  correlation_symbols?: string[];
  correlation_matrix?: number[][];
  current_factor_exposures?: Record<string, number>;
  baseline_factor_exposures?: Record<string, number>;
  concentration_threshold?: number;
  drawdown_threshold?: number;
  correlation_threshold?: number;
  factor_drift_threshold?: number;
}

export const alertsApi = {
  getAlerts: (input: HealthCheckInput) =>
    apiRequest<HealthCheckResponse>("/alerts", { method: "POST", body: input }),

  getHealth: (input: HealthCheckInput) =>
    apiRequest<HealthCheckResponse>("/analytics/health", { method: "POST", body: input }),

  runNotificationsNow: () => apiRequest<RunNotificationsResponse>("/alerts/run_now", { method: "POST" }),
};
