import { useState } from "react";
import { HoldingsAnalysisCard } from "../components/ai/HoldingsAnalysisCard";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { useAccounts } from "../hooks/usePortfolio";
import { useLangGraphAccess } from "../hooks/useLangGraphAccess";

const STORAGE_KEY = "stocknova_watchlist";

function loadWatchlist(): string[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : [];
  } catch {
    return [];
  }
}

function saveWatchlist(symbols: string[]) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(symbols));
}

export function WatchlistPage() {
  const { accounts } = useAccounts();
  const langGraph = useLangGraphAccess();
  const [accountId, setAccountId] = useState<number | null>(null);
  const [symbols, setSymbols] = useState<string[]>(loadWatchlist);
  const [input, setInput] = useState("");
  const [selected, setSelected] = useState<string | null>(null);

  function addSymbol() {
    const sym = input.trim().toUpperCase();
    if (!sym || symbols.includes(sym)) return;
    const next = [...symbols, sym];
    setSymbols(next);
    saveWatchlist(next);
    setInput("");
    setSelected(sym);
  }

  function removeSymbol(sym: string) {
    const next = symbols.filter((s) => s !== sym);
    setSymbols(next);
    saveWatchlist(next);
    if (selected === sym) setSelected(null);
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Watchlist</h1>
          <p className="text-sm text-slate-500">Track symbols of interest with the same multi-factor analysis as holdings.</p>
        </div>
        <AccountSelector accounts={accounts} selectedId={accountId} onChange={setAccountId} />
      </div>

      <Card title="Manage Watchlist">
        <div className="mb-4 flex gap-2">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value.toUpperCase())}
            onKeyDown={(e) => e.key === "Enter" && addSymbol()}
            placeholder="Add symbol (e.g. AAPL)"
            className="w-48 rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <Button onClick={addSymbol}>Add</Button>
        </div>

        {symbols.length === 0 ? (
          <p className="text-sm text-slate-400">No symbols yet. Add one above to start tracking.</p>
        ) : (
          <div className="flex flex-wrap gap-2">
            {symbols.map((sym) => (
              <div
                key={sym}
                className={`flex items-center gap-1 rounded-full border px-3 py-1 text-sm ${
                  selected === sym ? "border-brand-600 bg-brand-50" : "border-slate-300"
                }`}
              >
                <button type="button" onClick={() => setSelected(sym)} className="font-medium">
                  {sym}
                </button>
                <button
                  type="button"
                  onClick={() => removeSymbol(sym)}
                  className="ml-1 text-slate-400 hover:text-red-600"
                  aria-label={`Remove ${sym}`}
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

      <p className="text-xs text-slate-400">Watchlist is stored locally in your browser. Descriptive analysis only.</p>
    </div>
  );
}
