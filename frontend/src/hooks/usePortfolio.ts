import { useCallback, useState } from "react";
import { portfolioApi, type CreateAccountInput, type CreateTradeInput, type UpdateAccountInput, type UpdateTradeInput } from "../api/portfolio";
import type {
  Account,
  CsvIngestResult,
  PortfolioMarketSummary,
  PortfolioSignalsResponse,
  Position,
  Trade,
} from "../api/types";
import { useAsync } from "./useAsync";

export function useAccounts() {
  const { data, loading, error, refetch } = useAsync<Account[]>(() => portfolioApi.listAccounts(), []);
  return { accounts: data ?? [], loading, error, refetch };
}

export function useCreateAccount() {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const submit = useCallback(async (input: CreateAccountInput) => {
    setSubmitting(true);
    setError(null);
    try {
      return await portfolioApi.createAccount(input);
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setSubmitting(false);
    }
  }, []);

  return { submit, submitting, error };
}

export function useUpdateAccount() {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const submit = useCallback(async (accountId: number, input: UpdateAccountInput) => {
    setSubmitting(true);
    setError(null);
    try {
      return await portfolioApi.updateAccount(accountId, input);
    } catch (err) {
      const e = err instanceof Error ? err : new Error("Update account failed");
      setError(e);
      throw e;
    } finally {
      setSubmitting(false);
    }
  }, []);
  return { submit, submitting, error };
}

export function useDeleteAccount() {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const submit = useCallback(async (accountId: number) => {
    setSubmitting(true);
    setError(null);
    try {
      await portfolioApi.deleteAccount(accountId);
    } catch (err) {
      const e = err instanceof Error ? err : new Error("Delete account failed");
      setError(e);
      throw e;
    } finally {
      setSubmitting(false);
    }
  }, []);
  return { submit, submitting, error };
}

export function usePositions(accountId?: number) {
  const { data, loading, error, refetch } = useAsync<Position[]>(
    () => portfolioApi.listPositions(accountId),
    [accountId],
  );
  return { positions: data ?? [], loading, error, refetch };
}

const EMPTY_SUMMARY: PortfolioMarketSummary = {
  invested_value: 0,
  current_value: 0,
  unrealized_pnl: 0,
  unrealized_pnl_pct: 0,
  day_pnl: 0,
  day_pnl_pct: 0,
  positions: [],
  as_of: null,
};

export function usePositionsSummary(accountId?: number) {
  const { data, loading, error, refetch } = useAsync<PortfolioMarketSummary>(
    () => portfolioApi.getPositionsSummary(accountId),
    [accountId],
  );
  return { summary: data ?? EMPTY_SUMMARY, loading, error, refetch };
}

export function useTrades(accountId?: number) {
  const { data, loading, error, refetch } = useAsync<Trade[]>(
    () => portfolioApi.listTrades(accountId),
    [accountId],
  );
  return { trades: data ?? [], loading, error, refetch };
}

export function useCreateTrade() {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const submit = useCallback(async (input: CreateTradeInput) => {
    setSubmitting(true);
    setError(null);
    try {
      return await portfolioApi.createTrade(input);
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setSubmitting(false);
    }
  }, []);

  return { submit, submitting, error };
}

export function useUpdateTrade() {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const submit = useCallback(async (tradeId: number, input: UpdateTradeInput) => {
    setSubmitting(true);
    setError(null);
    try {
      return await portfolioApi.updateTrade(tradeId, input);
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setSubmitting(false);
    }
  }, []);

  return { submit, submitting, error };
}

export function useDeleteTrade() {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const submit = useCallback(async (tradeId: number) => {
    setSubmitting(true);
    setError(null);
    try {
      await portfolioApi.deleteTrade(tradeId);
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setSubmitting(false);
    }
  }, []);

  return { submit, submitting, error };
}

export function useCsvIngest() {
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const upload = useCallback(async (file: File): Promise<CsvIngestResult> => {
    setSubmitting(true);
    setError(null);
    try {
      return await portfolioApi.ingestCsv(file);
    } catch (err) {
      setError(err as Error);
      throw err;
    } finally {
      setSubmitting(false);
    }
  }, []);

  return { upload, submitting, error };
}

/** Explainable per-holding signals, market regime and attention list. */
export function usePortfolioSignals(accountId?: number) {
  const { data, loading, error, refetch } = useAsync<PortfolioSignalsResponse>(
    () => portfolioApi.getSignals(accountId),
    [accountId],
  );
  return { signals: data ?? null, loading, error, refetch };
}
