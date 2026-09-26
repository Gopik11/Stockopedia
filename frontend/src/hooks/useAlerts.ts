import { useCallback, useState } from "react";
import { alertsApi, type HealthCheckInput } from "../api/alerts";
import type { HealthCheckResponse, RunNotificationsResponse } from "../api/types";

export function useHealthCheck() {
  const [data, setData] = useState<HealthCheckResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const check = useCallback(async (input: HealthCheckInput) => {
    setLoading(true);
    setError(null);
    try {
      const result = await alertsApi.getAlerts(input);
      setData(result);
      return result;
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  return { data, loading, error, check };
}

export function useRunAlertNotifications() {
  const [data, setData] = useState<RunNotificationsResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const runNow = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await alertsApi.runNotificationsNow();
      setData(result);
      return result;
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  return { data, loading, error, runNow };
}
