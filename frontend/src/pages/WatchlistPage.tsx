import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { HoldingsAnalysisCard } from "../components/ai/HoldingsAnalysisCard";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { Table } from "../components/ui/Table";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { Spinner } from "../components/ui/Spinner";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { useAccounts } from "../hooks/usePortfolio";
import { useLangGraphAccess } from "../hooks/useLangGraphAccess";
import { addToWatchlist, listWatchlist, removeFromWatchlist, type WatchlistItem } from "../api/watchlist";
import { marketDataApi } from "../api/marketData";
import { apiRequest } from "../api/client";
import { formatCompactMoney, formatMoney, getActiveMarket } from "../market/format";
import { isEtf } from "../utils/assetType";

type QuoteRow = {
  item: WatchlistItem;
  price: number | null;
  changePct: number | null;
  currency: string | null;
  asOf: string | null;
  sector: string | null;
  pe: number | null;
  marketCap: number | null;
  loading: boolean;
};

type SnapshotMover = { symbol: string; name?: string; changePct?: number };

type Snapshot = {
  movers?: SnapshotMover[];
  indices?: { symbol: string; name: string; change: number | null }[];
  as_of?: string;
  source?: string;
};

/** Liquid names for search suggestions (market-aware). Not a full exchange universe. */
const US_SUGGEST = [
  "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AVGO", "JPM", "V",
  "UNH", "XOM", "JNJ", "WMT", "MA", "PG", "HD", "COST", "NFLX", "CRM",
  "SPY", "QQQ", "IWM", "DIA", "VTI", "VOO", "XLK", "XLF", "XLE",
];

const IN_SUGGEST = [
  "NSE:RELIANCE", "NSE:TCS", "NSE:INFY", "NSE:HDFCBANK", "NSE:ICICIBANK", "NSE:SBIN",
  "NSE:BHARTIARTL", "NSE:ITC", "NSE:LT", "NSE:KOTAKBANK", "NSE:HINDUNILVR",
  "NSE:AXISBANK", "NSE:BAJFINANCE", "NSE:MARUTI", "NSE:TATAMOTORS",
  "NSE:ASIANPAINT", "NSE:SUNPHARMA", "NSE:TITAN", "NSE:WIPRO", "NSE:ULTRACEMCO",
  "NSE:NIFTYBEES", "NSE:BANKBEES", "NSE:GOLDBEES", "NSE:ITBEES",
];

type AiStyle = "momentum" | "defensive" | "quality" | "broad" | "income";

const AI_STYLES: { id: AiStyle; label: string; hint: string }[] = [
  { id: "momentum", label: "Momentum", hint: "Recent relative strength among liquid names" },
  { id: "defensive", label: "Defensive", hint: "Staples / lower-beta style proxies" },
  { id: "quality", label: "Quality large-cap", hint: "Liquid mega-caps and blue chips" },
  { id: "broad", label: "Broad market", hint: "Index ETFs and core beta" },
  { id: "income", label: "Income tilt", hint: "Dividend-oriented liquid names / bond proxies where available" },
];

function scoreCandidates(
  style: AiStyle,
  movers: SnapshotMover[],
  universe: string[],
  already: Set<string>,
  limit: number,
): { symbol: string; reason: string; changePct: number | null }[] {
  const bySym = new Map<string, number | null>();
  for (const m of movers) {
    if (m.symbol) bySym.set(m.symbol.toUpperCase(), m.changePct ?? null);
  }
  const pool = Array.from(new Set([...movers.map((m) => m.symbol?.toUpperCase()).filter(Boolean) as string[], ...universe]));

  const scored = pool
    .filter((s) => !already.has(s))
    .map((symbol) => {
      const chg = bySym.get(symbol) ?? null;
      let score = 0;
      let reason = "Liquid coverage name";
      const etf = isEtf(symbol);

      if (style === "momentum") {
        score = chg ?? -999;
        reason = chg != null ? `Session move ${chg >= 0 ? "+" : ""}${chg.toFixed(2)}%` : "Liquid name (no session move yet)";
      } else if (style === "defensive") {
        const defensive =
          /XLP|PG|JNJ|KO|PEP|WMT|COST|HINDUNILVR|ITC|NESTLE|GOLDBEES/i.test(symbol) ||
          symbol.includes("GOLDBEES");
        score = (defensive ? 50 : 0) + (chg != null && Math.abs(chg) < 1.5 ? 10 : 0);
        reason = defensive ? "Defensive / staples-style proxy" : "Available liquid name";
      } else if (style === "quality") {
        const quality = /AAPL|MSFT|GOOGL|META|V|MA|TCS|INFY|HDFCBANK|RELIANCE/i.test(symbol);
        score = (quality ? 40 : 5) + (etf ? -20 : 0);
        reason = quality ? "Large-cap quality proxy" : "Liquid coverage";
      } else if (style === "broad") {
        score = etf || /SPY|QQQ|VTI|VOO|NIFTYBEES|BANKBEES|^GSPC|NIFTY/i.test(symbol) ? 60 : 0;
        reason = score > 0 ? "Index / broad-market vehicle" : "Single-name (lower priority for broad style)";
      } else {
        // income
        const income = /XLU|VYM|SCHD|JEPI|ITC|HINDUNILVR|COALINDIA|ONGC/i.test(symbol);
        score = income ? 55 : etf ? 15 : 5;
        reason = income ? "Income-oriented proxy" : "Liquid coverage";
      }
      return { symbol, reason, changePct: chg, score };
    })
    .sort((a, b) => b.score - a.score);

  return scored.slice(0, limit).map(({ symbol, reason, changePct }) => ({ symbol, reason, changePct }));
}

export function WatchlistPage() {
  const market = getActiveMarket();
  const { accounts } = useAccounts();
  const langGraph = useLangGraphAccess();
  const [accountId, setAccountId] = useState<number | null>(null);
  const [items, setItems] = useState<WatchlistItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const [selected, setSelected] = useState<string | null>(null);
  const [quotes, setQuotes] = useState<Record<string, QuoteRow>>({});
  const [movers, setMovers] = useState<SnapshotMover[]>([]);
  const [searchOpen, setSearchOpen] = useState(false);
  const [aiStyle, setAiStyle] = useState<AiStyle>("momentum");
  const [aiCount, setAiCount] = useState(5);
  const [aiSuggestions, setAiSuggestions] = useState<
    { symbol: string; reason: string; changePct: number | null }[]
  >([]);
  const [busySymbol, setBusySymbol] = useState<string | null>(null);
  const searchRef = useRef<HTMLDivElement>(null);

  const universe = market.code === "IN" ? IN_SUGGEST : US_SUGGEST;
  const owned = useMemo(() => new Set(items.map((i) => i.symbol.toUpperCase())), [items]);

  const searchHits = useMemo(() => {
    const q = input.trim().toUpperCase();
    const pool = Array.from(
      new Set([
        ...universe,
        ...movers.map((m) => m.symbol?.toUpperCase()).filter(Boolean) as string[],
      ]),
    );
    if (!q) return pool.slice(0, 12);
    return pool.filter((s) => s.includes(q) || s.replace(/^NSE:|^BSE:/, "").startsWith(q)).slice(0, 12);
  }, [input, universe, movers]);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await listWatchlist();
      setItems(data);
      if (data.length && !selected) setSelected(data[0].symbol);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load watchlist");
    } finally {
      setLoading(false);
    }
  }, [selected]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  useEffect(() => {
    let cancelled = false;
    apiRequest<Snapshot>("/market/snapshot", { skipAuthRefresh: true })
      .then((s) => {
        if (!cancelled) setMovers(s.movers ?? []);
      })
      .catch(() => {
        /* optional enrichment */
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // Enrich table rows with live/EOD quote + light fundamentals.
  useEffect(() => {
    let cancelled = false;
    const symbols = items.map((i) => i.symbol);
    if (symbols.length === 0) {
      setQuotes({});
      return;
    }

    setQuotes((prev) => {
      const next: Record<string, QuoteRow> = {};
      for (const item of items) {
        next[item.symbol] = prev[item.symbol]
          ? { ...prev[item.symbol], item, loading: true }
          : {
              item,
              price: null,
              changePct: null,
              currency: null,
              asOf: null,
              sector: null,
              pe: null,
              marketCap: null,
              loading: true,
            };
      }
      return next;
    });

    (async () => {
      for (const item of items) {
        if (cancelled) return;
        const symbol = item.symbol;
        const mover = movers.find((m) => m.symbol?.toUpperCase() === symbol.toUpperCase());
        let price: number | null = null;
        let currency: string | null = null;
        let asOf: string | null = null;
        let sector: string | null = null;
        let pe: number | null = null;
        let marketCap: number | null = null;
        try {
          const p = await marketDataApi.getPrice(symbol);
          price = p.price;
          currency = p.currency;
          asOf = p.as_of;
        } catch {
          /* leave null */
        }
        try {
          const s = await marketDataApi.getSector(symbol);
          sector = s.sector;
        } catch {
          /* optional */
        }
        try {
          const f = await marketDataApi.getFundamentals(symbol);
          pe = f.trailing_pe ?? null;
          marketCap = f.market_cap ?? null;
        } catch {
          /* optional */
        }
        if (cancelled) return;
        setQuotes((prev) => ({
          ...prev,
          [symbol]: {
            item,
            price,
            changePct: mover?.changePct ?? null,
            currency,
            asOf,
            sector,
            pe,
            marketCap,
            loading: false,
          },
        }));
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [items, movers]);

  useEffect(() => {
    function onDocClick(e: MouseEvent) {
      if (searchRef.current && !searchRef.current.contains(e.target as Node)) setSearchOpen(false);
    }
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, []);

  async function addSymbol(raw?: string) {
    const sym = (raw ?? input).trim().toUpperCase();
    if (!sym) return;
    setError(null);
    setBusySymbol(sym);
    try {
      await addToWatchlist(sym);
      setInput("");
      setSearchOpen(false);
      setSelected(sym);
      await refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to add symbol");
    } finally {
      setBusySymbol(null);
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

  function runAiBuilder() {
    const suggestions = scoreCandidates(aiStyle, movers, universe, owned, aiCount);
    setAiSuggestions(suggestions);
  }

  async function addAllSuggestions() {
    for (const s of aiSuggestions) {
      if (owned.has(s.symbol)) continue;
      try {
        await addToWatchlist(s.symbol);
      } catch {
        /* continue */
      }
    }
    await refresh();
  }

  const tableRows: QuoteRow[] = items.map((item) =>
    quotes[item.symbol] ?? {
      item,
      price: null,
      changePct: null,
      currency: null,
      asOf: null,
      sector: null,
      pe: null,
      marketCap: null,
      loading: true,
    },
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Watchlist</h1>
          <p className="text-sm text-slate-500">
            Search and track scrips with live/EOD context. Use the AI builder to draft a list from your
            preferred style — research inputs, not automated orders.
          </p>
        </div>
        <AccountSelector accounts={accounts} selectedId={accountId} onChange={setAccountId} />
      </div>

      {error && <ErrorBanner message={error} />}

      <Card title="Add symbol">
        <div ref={searchRef} className="relative max-w-xl">
          <div className="flex gap-2">
            <input
              type="text"
              value={input}
              onChange={(e) => {
                setInput(e.target.value.toUpperCase());
                setSearchOpen(true);
              }}
              onFocus={() => setSearchOpen(true)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  void addSymbol();
                }
              }}
              placeholder={market.code === "IN" ? "Search e.g. TCS, NSE:RELIANCE" : "Search e.g. AAPL, SPY"}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              aria-label="Search symbols"
              autoComplete="off"
            />
            <Button onClick={() => void addSymbol()} disabled={!input.trim() || busySymbol === input.trim().toUpperCase()}>
              {busySymbol === input.trim().toUpperCase() ? "Adding…" : "Add"}
            </Button>
          </div>
          {searchOpen && searchHits.length > 0 && (
            <ul className="absolute z-20 mt-1 max-h-64 w-full overflow-auto rounded-lg border border-slate-200 bg-white shadow-lg">
              {searchHits.map((sym) => (
                <li key={sym}>
                  <button
                    type="button"
                    className="flex w-full items-center justify-between px-3 py-2 text-left text-sm hover:bg-slate-50"
                    onClick={() => void addSymbol(sym)}
                    disabled={owned.has(sym) || busySymbol === sym}
                  >
                    <span className="font-medium text-slate-900">{sym}</span>
                    <span className="text-xs text-slate-400">
                      {owned.has(sym) ? "On list" : isEtf(sym) ? "ETF" : "Add"}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
        <p className="mt-2 text-xs text-slate-400">
          Suggestions combine liquid {market.code === "IN" ? "NSE" : "US"} names with today's movers. You can still type any symbol your data feed supports.
        </p>
      </Card>

      <Card title="AI watchlist builder">
        <p className="mb-3 text-sm text-slate-500">
          Choose a research style. Suggestions rank liquid names and session movers — a shortlist for
          review, not a buy list.
        </p>
        <div className="mb-3 flex flex-wrap gap-2">
          {AI_STYLES.map((s) => (
            <button
              key={s.id}
              type="button"
              onClick={() => setAiStyle(s.id)}
              className={`rounded-full border px-3 py-1 text-xs font-medium ${
                aiStyle === s.id
                  ? "border-brand-600 bg-brand-50 text-brand-700"
                  : "border-slate-300 text-slate-600"
              }`}
              title={s.hint}
            >
              {s.label}
            </button>
          ))}
        </div>
        <div className="mb-3 flex flex-wrap items-center gap-3">
          <label className="text-xs font-medium uppercase tracking-wide text-slate-500">
            Count{" "}
            <select
              className="ml-1 rounded border border-slate-300 px-2 py-1 text-sm normal-case"
              value={aiCount}
              onChange={(e) => setAiCount(Number(e.target.value))}
            >
              {[5, 8, 10].map((n) => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </select>
          </label>
          <Button onClick={runAiBuilder}>Generate shortlist</Button>
          {aiSuggestions.length > 0 && (
            <Button variant="secondary" onClick={() => void addAllSuggestions()}>
              Add all to watchlist
            </Button>
          )}
        </div>
        {aiSuggestions.length > 0 && (
          <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200">
            {aiSuggestions.map((s) => (
              <li key={s.symbol} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-sm">
                <div>
                  <span className="font-medium text-slate-900">{s.symbol}</span>
                  <span className="ml-2 text-xs text-slate-500">{s.reason}</span>
                  {s.changePct != null && (
                    <span className={`ml-2 text-xs ${s.changePct >= 0 ? "text-green-600" : "text-red-600"}`}>
                      {s.changePct >= 0 ? "+" : ""}
                      {s.changePct.toFixed(2)}%
                    </span>
                  )}
                </div>
                <Button
                  variant="secondary"
                  onClick={() => void addSymbol(s.symbol)}
                  disabled={owned.has(s.symbol) || busySymbol === s.symbol}
                >
                  {owned.has(s.symbol) ? "Added" : "Add"}
                </Button>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card title={`Positions · ${items.length}`}>
        {loading ? (
          <Spinner />
        ) : (
          <Table
            rows={tableRows}
            rowKey={(r) => r.item.id}
            emptyMessage="No symbols yet. Search above or generate an AI shortlist."
            columns={[
              {
                key: "symbol",
                header: "Symbol",
                render: (r) => (
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      className={`font-semibold hover:underline ${
                        selected === r.item.symbol ? "text-brand-700" : "text-slate-900"
                      }`}
                      onClick={() => setSelected(r.item.symbol)}
                    >
                      {r.item.symbol}
                    </button>
                    {isEtf(r.item.symbol) && (
                      <span className="rounded-full bg-indigo-100 px-1.5 py-0.5 text-[9px] font-semibold uppercase text-indigo-700">
                        ETF
                      </span>
                    )}
                  </div>
                ),
              },
              {
                key: "last",
                header: "Last",
                render: (r) =>
                  r.loading && r.price == null
                    ? "…"
                    : r.price != null
                      ? formatMoney(r.price, { currency: r.currency ?? undefined })
                      : "—",
              },
              {
                key: "chg",
                header: "Chg %",
                render: (r) =>
                  r.changePct == null ? (
                    "—"
                  ) : (
                    <span className={r.changePct >= 0 ? "text-green-600" : "text-red-600"}>
                      {r.changePct >= 0 ? "+" : ""}
                      {r.changePct.toFixed(2)}%
                    </span>
                  ),
              },
              {
                key: "sector",
                header: "Sector",
                render: (r) => r.sector ?? "—",
              },
              {
                key: "pe",
                header: "P/E",
                render: (r) => (r.pe != null ? r.pe.toFixed(1) : "—"),
              },
              {
                key: "mcap",
                header: "Mkt cap",
                render: (r) => (r.marketCap != null ? formatCompactMoney(r.marketCap) : "—"),
              },
              {
                key: "asof",
                header: "As of",
                render: (r) => (r.asOf ? String(r.asOf).slice(0, 16) : "—"),
              },
              {
                key: "actions",
                header: "",
                render: (r) => (
                  <div className="flex items-center gap-2 whitespace-nowrap">
                    <Link
                      to={`/stock/${encodeURIComponent(r.item.symbol)}`}
                      className="text-brand-600 hover:underline"
                    >
                      Open
                    </Link>
                    <button
                      type="button"
                      className="text-slate-400 hover:text-red-600"
                      onClick={() => void removeSymbol(r.item)}
                      aria-label={`Remove ${r.item.symbol}`}
                    >
                      Remove
                    </button>
                  </div>
                ),
              },
            ]}
          />
        )}
      </Card>

      {selected && langGraph.research && (
        <HoldingsAnalysisCard symbol={selected} accountId={accountId} />
      )}

      {selected && !langGraph.research && (
        <Card title="Research depth">
          <p className="text-sm text-slate-500">
            Multi-factor lab analysis needs research capabilities on this deployment. You can still track
            quotes in the table and open the stock page for fundamentals and outlook.
          </p>
          <Link to={`/stock/${encodeURIComponent(selected)}`} className="mt-2 inline-block text-sm text-brand-600 hover:underline">
            Open {selected} detail →
          </Link>
        </Card>
      )}

      <p className="text-xs text-slate-400">
        Watchlist is saved to your account. Quotes and scores are descriptive research inputs — not an
        order to buy or sell.
      </p>
    </div>
  );
}
