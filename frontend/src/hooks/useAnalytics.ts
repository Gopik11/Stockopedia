import { useCallback, useState } from "react";
import { analyticsApi } from "../api/analytics";
import type { CorrelationResponse, DrawdownResponse, VolatilityResponse } from "../api/types";

export function useVolatility() {
  const [data, setData] = useState<VolatilityResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const compute = useCallback(async (prices: number[]) => {
    setLoading(true);
    setError(null);
    try {
      const result = await analyticsApi.volatility(prices);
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

export function useDrawdown() {
  const [data, setData] = useState<DrawdownResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const compute = useCallback(async (prices: number[]) => {
    setLoading(true);
    setError(null);
    try {
      const result = await analyticsApi.drawdown(prices);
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

export function useCorrelation() {
  const [data, setData] = useState<CorrelationResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const compute = useCallback(async (returns: Record<string, number[]>) => {
    setLoading(true);
    setError(null);
    try {
      const result = await analyticsApi.correlation(returns);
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
