import { apiRequest } from "./client";
import type {
  FactorForecastResponse,
  MLSignalResponse,
  PortfolioDataResponse,
  PortfolioRiskForecastResponse,
  RegimeResponse,
  SectorRotationResult,
  StressResponse,
  VolatilityForecastResponse,
} from "./types";

export interface VolatilityForecastInput {
  prices: number[];
  horizon?: number;
  ewma_lambda?: number;
  rolling_window?: number;
  spike_threshold_multiplier?: number;
}

export interface RegimeInput {
  prices: number[];
  window?: number;
  history_step?: number;
}

export interface FactorForecastInput {
  instrument_returns: Record<string, number[]>;
  factor_returns: Record<string, number[]>;
  rolling_window?: number;
  horizon?: number;
  pca_components?: number;
}

export interface StressInput {
  returns_by_symbol: Record<string, number[]>;
  weights: Record<string, number>;
  shock_symbol: string;
  shock_pct?: number;
  rolling_window?: number;
  horizon?: number;
  spike_threshold?: number;
}

export interface SectorRotationInput {
  returns_by_symbol: Record<string, number[]>;
  weights: Record<string, number>;
  sector_by_symbol: Record<string, string>;
  shock_sector: string;
  shock_pct?: number;
}

/** Send `symbol` for the stored research score (no refit), `prices` for the
 * legacy per-request model, `universe` (Enterprise Lab) for the ranking. */
export interface MLSignalInput {
  prices?: number[];
  symbol?: string;
  horizon?: 5 | 21 | 63;
  universe?: boolean;
  model_type?: "random_forest" | "gradient_boosting";
  anomaly_contamination?: number;
}

export interface PortfolioRiskForecastInput {
  returns_by_symbol: Record<string, number[]>;
  weights: Record<string, number>;
  factor_returns?: Record<string, number[]>;
  rolling_window?: number;
  horizon_days?: number;
  num_simulations?: number;
  ewma_lambda?: number;
}

export const predictiveApi = {
  volatility: (input: VolatilityForecastInput) =>
    apiRequest<VolatilityForecastResponse>("/predict/volatility", { method: "POST", body: input }),

  regime: (input: RegimeInput) => apiRequest<RegimeResponse>("/predict/regime", { method: "POST", body: input }),

  factors: (input: FactorForecastInput) =>
    apiRequest<FactorForecastResponse>("/predict/factors", { method: "POST", body: input }),

  stress: (input: StressInput) => apiRequest<StressResponse>("/predict/stress", { method: "POST", body: input }),

  sectorRotation: (input: SectorRotationInput) =>
    apiRequest<SectorRotationResult>("/predict/stress/sector-rotation", { method: "POST", body: input }),

  signals: (input: MLSignalInput) =>
    apiRequest<MLSignalResponse>("/predict/signals", { method: "POST", body: input }),

  portfolioRisk: (input: PortfolioRiskForecastInput) =>
    apiRequest<PortfolioRiskForecastResponse>("/predict/portfolio_risk", { method: "POST", body: input }),

  portfolioData: (accountId: number) =>
    apiRequest<PortfolioDataResponse>(`/predict/portfolio_data/${accountId}`),
};
