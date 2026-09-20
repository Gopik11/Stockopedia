import { useCallback, useState } from "react";
import { aiApi, type DailyBriefingInput, type PredictiveInsightsInput } from "../api/ai";
import type {
  CompanySynopsisResponse,
  DailyBriefingResponse,
  PredictiveInsightsResponse,
  SummaryResponse,
} from "../api/types";
import { useAsync } from "./useAsync";

export function useAiSummary() {
  const [data, setData] = useState<SummaryResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const generate = useCallback(async (accountId: number) => {
    setLoading(true);
    setError(null);
    try {
      const result = await aiApi.summarizeAccount(accountId);
      setData(result);
      return result;
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  return { data, loading, error, generate };
}

export function useDailyBriefing() {
  const [data, setData] = useState<DailyBriefingResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const generate = useCallback(async (input: DailyBriefingInput) => {
    setLoading(true);
    setError(null);
    try {
      const result = await aiApi.dailyBriefing(input);
      setData(result);
      return result;
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  return { data, loading, error, generate };
}

export function useCompanySynopsis(symbol: string | undefined) {
  const { data, loading, error, refetch } = useAsync<CompanySynopsisResponse | null>(() => {
    if (!symbol) return Promise.resolve(null);
    return aiApi.getCompanySynopsis(symbol);
  }, [symbol]);

  return { data, loading, error, refetch };
}

export function usePredictiveInsights() {
  const [data, setData] = useState<PredictiveInsightsResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const generate = useCallback(async (input: PredictiveInsightsInput) => {
    setLoading(true);
    setError(null);
    try {
      const result = await aiApi.predictiveInsights(input);
      setData(result);
      return result;
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  return { data, loading, error, generate };
}
