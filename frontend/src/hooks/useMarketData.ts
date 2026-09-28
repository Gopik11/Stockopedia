import { marketDataApi } from "../api/marketData";
import type { FundamentalsResponse, NewsItem, PriceHistorySeries, PriceResponse } from "../api/types";
import { useAsync } from "./useAsync";

export function usePrice(symbol: string | undefined) {
  const { data, loading, error, refetch } = useAsync<PriceResponse | null>(() => {
    if (!symbol) return Promise.resolve(null);
    return marketDataApi.getPrice(symbol);
  }, [symbol]);

  return { price: data, loading, error, refetch };
}

const EMPTY_PRICE_HISTORY: PriceHistorySeries = { symbol: "", points: [] };

export function usePriceHistory(symbol: string | undefined) {
  const { data, loading, error, refetch } = useAsync<PriceHistorySeries>(() => {
    if (!symbol) return Promise.resolve(EMPTY_PRICE_HISTORY);
    return marketDataApi.getPriceHistory(symbol);
  }, [symbol]);

  return { priceHistory: data ?? EMPTY_PRICE_HISTORY, loading, error, refetch };
}

export function useFundamentals(symbol: string | undefined) {
  const { data, loading, error, refetch } = useAsync<FundamentalsResponse | null>(() => {
    if (!symbol) return Promise.resolve(null);
    return marketDataApi.getFundamentals(symbol);
  }, [symbol]);

  return { fundamentals: data, loading, error, refetch };
}

export function useNews(symbol: string | undefined) {
  const { data, loading, error, refetch } = useAsync<NewsItem[]>(() => {
    if (!symbol) return Promise.resolve([]);
    return marketDataApi.getNews(symbol).then((r) => r.items);
  }, [symbol]);

  return { news: data ?? [], loading, error, refetch };
}
