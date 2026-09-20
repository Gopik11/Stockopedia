import { useCallback, useState } from "react";
import { onboardingApi } from "../api/onboarding";
import type { AskQuestionResponse, ModuleGuidesResponse } from "../api/types";
import { useAsync } from "./useAsync";

export function useModuleGuides() {
  const { data, loading, error } = useAsync<ModuleGuidesResponse | null>(() => onboardingApi.getGuides(), []);
  return { modules: data?.modules ?? [], disclaimer: data?.disclaimer ?? "", loading, error };
}

export function useAskQuestion() {
  const [data, setData] = useState<AskQuestionResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const ask = useCallback(async (question: string) => {
    setLoading(true);
    setError(null);
    try {
      const result = await onboardingApi.ask(question);
      setData(result);
      return result;
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  return { data, loading, error, ask };
}
