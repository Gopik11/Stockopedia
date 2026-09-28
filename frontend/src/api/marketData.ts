import { apiRequest } from "./client";
import type {
  FundamentalsResponse,
  FxRateResponse,
  NewsResponse,
  PriceHistoryIngestResult,
  PriceHistorySeries,
  PriceResponse,
  SectorResponse,
} from "./types";

export const marketDataApi = {
  getPrice: (symbol: string) => apiRequest<PriceResponse>(`/market_data/price/${symbol}`),

  getFxRate: (base: string, quote: string) =>
    apiRequest<FxRateResponse>("/market_data/fx", { query: { base, quote } }),

  getSector: (symbol: string) => apiRequest<SectorResponse>(`/market_data/sector/${symbol}`),

  getFundamentals: (symbol: string) => apiRequest<FundamentalsResponse>(`/market_data/fundamentals/${symbol}`),

  getNews: (symbol: string) => apiRequest<NewsResponse>(`/market_data/news/${symbol}`),

  ingestPriceHistory: (file: File) => {
    const formData = new FormData();
    formData.append("file", file);
    return apiRequest<PriceHistoryIngestResult>("/market_data/price_history/ingest", {
      method: "POST",
      body: formData,
    });
  },

  getPriceHistory: (symbol: string) => apiRequest<PriceHistorySeries>(`/market_data/price_history/${symbol}`),
};
