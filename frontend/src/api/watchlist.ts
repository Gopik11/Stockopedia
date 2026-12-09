import { apiRequest } from "./client";

export interface WatchlistMeta {
  id: string;
  name: string;
  item_count: number;
  created_at: string | null;
  updated_at: string | null;
}

export interface WatchlistItem {
  id: string;
  list_id: string;
  symbol: string;
  notes: string | null;
  created_at: string;
}

export function listWatchlists(): Promise<WatchlistMeta[]> {
  return apiRequest<WatchlistMeta[]>("/watchlist/lists");
}

export function createWatchlist(name: string): Promise<WatchlistMeta> {
  return apiRequest<WatchlistMeta>("/watchlist/lists", {
    method: "POST",
    body: { name },
  });
}

export function renameWatchlist(id: string, name: string): Promise<WatchlistMeta> {
  return apiRequest<WatchlistMeta>(`/watchlist/lists/${id}`, {
    method: "PATCH",
    body: { name },
  });
}

export function deleteWatchlist(id: string): Promise<void> {
  return apiRequest<void>(`/watchlist/lists/${id}`, { method: "DELETE" });
}

export function listWatchlist(listId?: string): Promise<WatchlistItem[]> {
  return apiRequest<WatchlistItem[]>("/watchlist", {
    query: listId ? { list_id: listId } : undefined,
  });
}

export function addToWatchlist(
  symbol: string,
  opts?: { listId?: string; notes?: string },
): Promise<WatchlistItem> {
  return apiRequest<WatchlistItem>("/watchlist", {
    method: "POST",
    body: { symbol, list_id: opts?.listId, notes: opts?.notes },
  });
}

export function removeFromWatchlist(id: string): Promise<void> {
  return apiRequest<void>(`/watchlist/${id}`, { method: "DELETE" });
}
