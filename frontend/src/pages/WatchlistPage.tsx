import { useEffect, useState } from "react";
import { HoldingsAnalysisCard } from "../components/ai/HoldingsAnalysisCard";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { Spinner } from "../components/ui/Spinner";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { useAccounts } from "../hooks/usePortfolio";
import { useLangGraphAccess } from "../hooks/useLangGraphAccess";
import { addToWatchlist, listWatchlist, removeFromWatchlist, type WatchlistItem } from "../api/watchlist";
import { isEtf } from "../utils/assetType";

export function WatchlistPage() {
  const { accounts } = useAccounts();
  const langGraph = useLangGraphAccess();
  const [accountId, setAccountId] = useState<number | null>(null);
  const [items, setItems] = useState<WatchlistItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [selected, setSelected] = useState<string | null>(null);

  async function refresh() {
    setLoading(true);
    setError(null);
    try {
      const data = await listWatchlist();
      setItems(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load watchlist");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  async function addSymbol() {
    const sym = input.trim().toUpperCase();
    if (!sym) return;
    setError(null);
    try {
      await addToWatchlist(sym);
      setInput("");
      setSelected(sym);
      await refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to add symbol");
    }
  }

  async function removeSymbol(item: WatchlistItem) {
    setError(null);
    try {
      await removeFromWatchlist(item.id);
      if (selected === item.symbol) setSelected(null);
      await refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to remove symbol");
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Watchlist</h1>
          <p className="text-sm text-slate-500">Track symbols of interest with the same multi-factor analysis as holdings. Synced across devices.</p>
        </div>
        <AccountSelector accounts={accounts} selectedId={accountId} onChange={setAccountId} />
      </div>

      {error && <ErrorBanner message={error} />}

      <Card title="Manage Watchlist">
        <div className="mb-4 flex gap-2">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value.toUpperCase())}
            onKeyDown={(e) => e.key === "Enter" && addSymbol()}
            placeholder="Add symbol (e.g. AAPL, SPY)"
            className="w-48 rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <Button onClick={addSymbol}>Add</Button>
        </div>

        {loading ? (
          <Spinner />
        ) : items.length === 0 ? (
          <p className="text-sm text-slate-400">No symbols yet. Add one above to start tracking.</p>
        ) : (
          <div className="flex flex-wrap gap-2">
            {items.map((item) => (
              <div
                key={item.id}
                className={`flex items-center gap-1 rounded-full border px-3 py-1 text-sm ${
                  selected === item.symbol ? "border-brand-600 bg-brand-50" : "border-slate-300"
                }`}
              >
                <button type="button" onClick={() => setSelected(item.symbol)} className="font-medium">
                  {item.symbol}
                </button>
                {isEtf(item.symbol) && (
                  <span className="rounded-full bg-indigo-100 px-1.5 py-0.5 text-[9px] font-semibold uppercase text-indigo-700">
                    ETF
                  </span>
                )}
                <button
                  type="button"
                  onClick={() => removeSymbol(item)}
                  className="ml-1 text-slate-400 hover:text-red-600"
                  aria-label={`Remove ${item.symbol}`}
                >
                  ×
                </button>
              </div>
            ))}
          </div>
        )}
      </Card>

      {selected && langGraph.research && (
        <HoldingsAnalysisCard symbol={selected} accountId={accountId} />
      )}

      {selected && !langGraph.research && (
        <Card>
          <p className="text-sm text-slate-500">
            Multi-factor analysis requires research data (Lab plan). You can still track symbols here.
          </p>
        </Card>
      )}

      <p className="text-xs text-slate-400">Watchlist is saved to your account. Descriptive analysis only. Not investment advice.</p>
    </div>
  );
}
