import { apiRequest } from "./client";

export interface WatchlistItem {
  id: string;
  symbol: string;
  notes: string | null;
  created_at: string;
}

export function listWatchlist(): Promise<WatchlistItem[]> {
  return apiRequest<WatchlistItem[]>("/watchlist");
}

export function addToWatchlist(symbol: string, notes?: string): Promise<WatchlistItem> {
  return apiRequest<WatchlistItem>("/watchlist", {
    method: "POST",
    body: { symbol, notes },
  });
}

export function removeFromWatchlist(id: string): Promise<void> {
  return apiRequest<void>(`/watchlist/${id}`, { method: "DELETE" });
}
