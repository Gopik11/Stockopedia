import { useCallback, useState } from "react";
import {
  predictiveApi,
  type FactorForecastInput,
  type MLSignalInput,
  type PortfolioRiskForecastInput,
  type RegimeInput,
  type SectorRotationInput,
  type StressInput,
  type VolatilityForecastInput,
} from "../api/predictive";
import type {
  FactorForecastResponse,
  MLSignalResponse,
  PortfolioRiskForecastResponse,
  RegimeResponse,
  SectorRotationResult,
  StressResponse,
  VolatilityForecastResponse,
} from "../api/types";

export function useVolatilityForecast() {
  const [data, setData] = useState<VolatilityForecastResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const compute = useCallback(async (input: VolatilityForecastInput) => {
    setLoading(true);
    setError(null);
    try {
      const result = await predictiveApi.volatility(input);
      setData(result);
      return result;
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  return { data, loading, error, compute };
}

export function useRegimeDetection() {
  const [data, setData] = useState<RegimeResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const compute = useCallback(async (input: RegimeInput) => {
    setLoading(true);
    setError(null);
    try {
      const result = await predictiveApi.regime(input);
      setData(result);
      return result;
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  return { data, loading, error, compute };
}

export function useFactorForecast() {
  const [data, setData] = useState<FactorForecastResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const compute = useCallback(async (input: FactorForecastInput) => {
    setLoading(true);
    setError(null);
    try {
      const result = await predictiveApi.factors(input);
      setData(result);
      return result;
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  return { data, loading, error, compute };
}

export function useStressForecast() {
  const [data, setData] = useState<StressResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const compute = useCallback(async (input: StressInput) => {
    setLoading(true);
    setError(null);
    try {
      const result = await predictiveApi.stress(input);
      setData(result);
      return result;
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  return { data, loading, error, compute };
}

export function useSectorRotationForecast() {
  const [data, setData] = useState<SectorRotationResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const compute = useCallback(async (input: SectorRotationInput) => {
    setLoading(true);
    setError(null);
    try {
      const result = await predictiveApi.sectorRotation(input);
      setData(result);
      return result;
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  return { data, loading, error, compute };
}

export function useMLSignals() {
  const [data, setData] = useState<MLSignalResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const compute = useCallback(async (input: MLSignalInput) => {
    setLoading(true);
    setError(null);
    try {
      const result = await predictiveApi.signals(input);
      setData(result);
      return result;
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  return { data, loading, error, compute };
}

export function usePortfolioRiskForecast() {
  const [data, setData] = useState<PortfolioRiskForecastResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const compute = useCallback(async (input: PortfolioRiskForecastInput) => {
    setLoading(true);
    setError(null);
    try {
      const result = await predictiveApi.portfolioRisk(input);
      setData(result);
      return result;
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  return { data, loading, error, compute };
}
