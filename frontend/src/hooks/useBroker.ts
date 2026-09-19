import { useCallback, useState } from "react";
import { brokerApi } from "../api/broker";
import type {
  BrokerConnectResponse,
  BrokerCredentialsInput,
  SyncPositionsResult,
  SyncTradesResult,
} from "../api/types";

export function useBrokerConnect() {
  const [data, setData] = useState<BrokerConnectResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const connect = useCallback(async (accountId: number, credentials: BrokerCredentialsInput) => {
    setLoading(true);
    setError(null);
    try {
      const result = await brokerApi.connect(accountId, credentials);
      setData(result);
      return result;
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  return { data, loading, error, connect };
}

export function useBrokerSync() {
  const [positionsResult, setPositionsResult] = useState<SyncPositionsResult | null>(null);
  const [tradesResult, setTradesResult] = useState<SyncTradesResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const syncPositions = useCallback(async (accountId: number, credentials?: BrokerCredentialsInput) => {
    setLoading(true);
    setError(null);
    try {
      const result = await brokerApi.syncPositions(accountId, credentials);
      setPositionsResult(result);
      return result;
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  const syncTrades = useCallback(async (accountId: number, credentials?: BrokerCredentialsInput) => {
    setLoading(true);
    setError(null);
    try {
      const result = await brokerApi.syncTrades(accountId, credentials);
      setTradesResult(result);
      return result;
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setLoading(false);
    }
  }, []);

  return { positionsResult, tradesResult, loading, error, syncPositions, syncTrades };
}
