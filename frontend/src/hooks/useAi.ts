import { useCallback, useState } from "react";
import { aiApi, type DailyBriefingInput, type PredictiveInsightsInput } from "../api/ai";
import type { DailyBriefingResponse, PredictiveInsightsResponse, SummaryResponse } from "../api/types";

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
