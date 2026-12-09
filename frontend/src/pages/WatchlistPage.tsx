import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { HoldingsAnalysisCard } from "../components/ai/HoldingsAnalysisCard";
import { Button } from "../components/ui/Button";
import { Table } from "../components/ui/Table";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { Spinner } from "../components/ui/Spinner";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { useAccounts } from "../hooks/usePortfolio";
import { useLangGraphAccess } from "../hooks/useLangGraphAccess";
import {
  addToWatchlist,
  createWatchlist,
  deleteWatchlist,
  listWatchlist,
  listWatchlists,
  removeFromWatchlist,
  type WatchlistItem,
  type WatchlistMeta,
} from "../api/watchlist";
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
type Snapshot = { movers?: SnapshotMover[] };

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
  { id: "momentum", label: "Momentum", hint: "Relative strength among liquid names" },
  { id: "defensive", label: "Defensive", hint: "Staples / lower-beta proxies" },
  { id: "quality", label: "Quality", hint: "Large-cap quality proxies" },
  { id: "broad", label: "Broad beta", hint: "Index ETFs and core exposure" },
  { id: "income", label: "Income", hint: "Dividend-oriented liquid names" },
];

function scoreCandidates(
  style: AiStyle,
  movers: SnapshotMover[],
  universe: string[],
  already: Set<string>,
  limit: number,
) {
  const bySym = new Map<string, number | null>();
  for (const m of movers) if (m.symbol) bySym.set(m.symbol.toUpperCase(), m.changePct ?? null);
  const pool = Array.from(
    new Set([
      ...(movers.map((m) => m.symbol?.toUpperCase()).filter(Boolean) as string[]),
      ...universe,
    ]),
  );
  return pool
    .filter((s) => !already.has(s))
    .map((symbol) => {
      const chg = bySym.get(symbol) ?? null;
      const etf = isEtf(symbol);
      let score = 0;
      let reason = "Liquid coverage";
      if (style === "momentum") {
        score = chg ?? -999;
        reason = chg != null ? `Session ${chg >= 0 ? "+" : ""}${chg.toFixed(2)}%` : "Liquid name";
      } else if (style === "defensive") {
        const hit = /XLP|PG|JNJ|KO|PEP|WMT|COST|HINDUNILVR|ITC|GOLDBEES/i.test(symbol);
        score = (hit ? 50 : 0) + (chg != null && Math.abs(chg) < 1.5 ? 10 : 0);
        reason = hit ? "Defensive proxy" : "Liquid coverage";
      } else if (style === "quality") {
        const hit = /AAPL|MSFT|GOOGL|META|V|MA|TCS|INFY|HDFCBANK|RELIANCE/i.test(symbol);
        score = (hit ? 40 : 5) + (etf ? -20 : 0);
        reason = hit ? "Quality large-cap" : "Liquid coverage";
      } else if (style === "broad") {
        score = etf || /SPY|QQQ|VTI|VOO|NIFTYBEES|BANKBEES/i.test(symbol) ? 60 : 0;
        reason = score > 0 ? "Broad-market vehicle" : "Single-name";
      } else {
        const hit = /XLU|VYM|SCHD|JEPI|ITC|HINDUNILVR|ONGC/i.test(symbol);
        score = hit ? 55 : etf ? 15 : 5;
        reason = hit ? "Income proxy" : "Liquid coverage";
      }
      return { symbol, reason, changePct: chg, score };
    })
    .sort((a, b) => b.score - a.score)
    .slice(0, limit)
    .map(({ symbol, reason, changePct }) => ({ symbol, reason, changePct }));
}

export function WatchlistPage() {
  const market = getActiveMarket();
  const { accounts } = useAccounts();
  const langGraph = useLangGraphAccess();
  const [accountId, setAccountId] = useState<number | null>(null);
  const [lists, setLists] = useState<WatchlistMeta[]>([]);
  const [activeListId, setActiveListId] = useState<string | null>(null);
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
  const [newListName, setNewListName] = useState("");
  const [saveAsOpen, setSaveAsOpen] = useState(false);
  const searchRef = useRef<HTMLDivElement>(null);

  const universe = market.code === "IN" ? IN_SUGGEST : US_SUGGEST;
  const owned = useMemo(() => new Set(items.map((i) => i.symbol.toUpperCase())), [items]);
  const activeList = lists.find((l) => l.id === activeListId) ?? lists[0] ?? null;

  const searchHits = useMemo(() => {
    const q = input.trim().toUpperCase();
    const pool = Array.from(
      new Set([
        ...universe,
        ...(movers.map((m) => m.symbol?.toUpperCase()).filter(Boolean) as string[]),
      ]),
    );
    if (!q) return pool.slice(0, 12);
    return pool
      .filter((s) => s.includes(q) || s.replace(/^NSE:|^BSE:/, "").startsWith(q))
      .slice(0, 12);
  }, [input, universe, movers]);

  const refreshLists = useCallback(async () => {
    const data = await listWatchlists();
    setLists(data);
    setActiveListId((prev) => prev ?? data[0]?.id ?? null);
    return data;
  }, []);

  const refreshItems = useCallback(async (listId: string | null) => {
    if (!listId) {
      setItems([]);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const data = await listWatchlist(listId);
      setItems(data);
      if (data.length) setSelected((s) => s ?? data[0].symbol);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load watchlist");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void (async () => {
      try {
        const data = await refreshLists();
        const id = data[0]?.id ?? null;
        setActiveListId(id);
        await refreshItems(id);
      } catch (e) {
        setError(e instanceof Error ? e.message : "Failed to load lists");
        setLoading(false);
      }
    })();
  }, [refreshLists, refreshItems]);

  useEffect(() => {
    if (activeListId) void refreshItems(activeListId);
  }, [activeListId, refreshItems]);

  useEffect(() => {
    let cancelled = false;
    apiRequest<Snapshot>("/market/snapshot", { skipAuthRefresh: true })
      .then((s) => {
        if (!cancelled) setMovers(s.movers ?? []);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    if (items.length === 0) {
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
          /* */
        }
        try {
          sector = (await marketDataApi.getSector(symbol)).sector;
        } catch {
          /* */
        }
        try {
          const f = await marketDataApi.getFundamentals(symbol);
          pe = f.trailing_pe ?? null;
          marketCap = f.market_cap ?? null;
        } catch {
          /* */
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
    if (!sym || !activeListId) return;
    setError(null);
    setBusySymbol(sym);
    try {
      await addToWatchlist(sym, { listId: activeListId });
      setInput("");
      setSearchOpen(false);
      setSelected(sym);
      await refreshItems(activeListId);
      await refreshLists();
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
      await refreshItems(activeListId);
      await refreshLists();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to remove");
    }
  }

  async function handleCreateList(name: string, seedFromActive = false) {
    const n = name.trim();
    if (!n) return;
    setError(null);
    try {
      const wl = await createWatchlist(n);
      if (seedFromActive && items.length) {
        for (const it of items) {
          try {
            await addToWatchlist(it.symbol, { listId: wl.id });
          } catch {
            /* */
          }
        }
      }
      await refreshLists();
      setActiveListId(wl.id);
      setNewListName("");
      setSaveAsOpen(false);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not create list");
    }
  }

  async function handleDeleteList(id: string) {
    if (lists.length <= 1) return;
    setError(null);
    try {
      await deleteWatchlist(id);
      const data = await refreshLists();
      const next = data[0]?.id ?? null;
      setActiveListId(next);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not delete list");
    }
  }

  function runAiBuilder() {
    setAiSuggestions(scoreCandidates(aiStyle, movers, universe, owned, aiCount));
  }

  async function addAllSuggestions() {
    if (!activeListId) return;
    for (const s of aiSuggestions) {
      if (owned.has(s.symbol)) continue;
      try {
        await addToWatchlist(s.symbol, { listId: activeListId });
      } catch {
        /* */
      }
    }
    await refreshItems(activeListId);
    await refreshLists();
  }

  async function saveAiAsNamedList() {
    const label = `AI ${AI_STYLES.find((s) => s.id === aiStyle)?.label ?? "List"} ${new Date()
      .toISOString()
      .slice(0, 10)}`;
    try {
      const wl = await createWatchlist(label);
      for (const s of aiSuggestions) {
        try {
          await addToWatchlist(s.symbol, { listId: wl.id });
        } catch {
          /* */
        }
      }
      await refreshLists();
      setActiveListId(wl.id);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not save AI list");
    }
  }

  const tableRows: QuoteRow[] = items.map(
    (item) =>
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
      {/* Hero */}
      <div className="relative overflow-hidden rounded-2xl border border-slate-200/80 bg-gradient-to-br from-slate-950 via-slate-900 to-indigo-950 p-6 text-white shadow-xl">
        <div className="pointer-events-none absolute -right-16 -top-16 h-56 w-56 rounded-full bg-cyan-400/20 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-20 left-1/3 h-48 w-48 rounded-full bg-violet-500/20 blur-3xl" />
        <div className="relative flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.2em] text-cyan-300/90">
              Intelligence desk
            </p>
            <h1 className="mt-1 text-2xl font-semibold tracking-tight sm:text-3xl">Watchlist</h1>
            <p className="mt-2 max-w-xl text-sm text-slate-300">
              Named lists you can reopen anytime. Search scrips, enrich with EOD context, and draft AI
              shortlists by research style.
            </p>
          </div>
          <AccountSelector accounts={accounts} selectedId={accountId} onChange={setAccountId} />
        </div>
      </div>

      {error && <ErrorBanner message={error} />}

      <div className="grid gap-5 lg:grid-cols-[240px_1fr]">
        {/* Saved lists rail */}
        <aside className="rounded-2xl border border-slate-200 bg-white/80 p-4 shadow-sm backdrop-blur">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-500">Saved lists</h2>
            <button
              type="button"
              className="text-xs font-medium text-indigo-600 hover:text-indigo-800"
              onClick={() => setSaveAsOpen((v) => !v)}
            >
              + New
            </button>
          </div>
          {saveAsOpen && (
            <div className="mb-3 space-y-2 rounded-xl border border-indigo-100 bg-indigo-50/50 p-2">
              <input
                value={newListName}
                onChange={(e) => setNewListName(e.target.value)}
                placeholder="List name"
                className="w-full rounded-lg border border-slate-200 px-2 py-1.5 text-sm"
              />
              <div className="flex flex-col gap-1">
                <Button onClick={() => void handleCreateList(newListName, false)}>Create empty</Button>
                <Button variant="secondary" onClick={() => void handleCreateList(newListName, true)}>
                  Save current as…
                </Button>
              </div>
            </div>
          )}
          <ul className="space-y-1">
            {lists.map((l) => (
              <li key={l.id}>
                <button
                  type="button"
                  onClick={() => setActiveListId(l.id)}
                  className={`group flex w-full items-center justify-between rounded-xl px-3 py-2 text-left text-sm transition ${
                    activeListId === l.id
                      ? "bg-gradient-to-r from-indigo-600 to-cyan-600 text-white shadow-md"
                      : "text-slate-700 hover:bg-slate-50"
                  }`}
                >
                  <span className="truncate font-medium">{l.name}</span>
                  <span
                    className={`ml-2 rounded-full px-1.5 text-[10px] ${
                      activeListId === l.id ? "bg-white/20" : "bg-slate-100 text-slate-500"
                    }`}
                  >
                    {l.item_count}
                  </span>
                </button>
                {lists.length > 1 && activeListId === l.id && (
                  <button
                    type="button"
                    className="mt-0.5 w-full text-left text-[10px] text-slate-400 hover:text-red-500"
                    onClick={() => void handleDeleteList(l.id)}
                  >
                    Delete list
                  </button>
                )}
              </li>
            ))}
          </ul>
        </aside>

        <div className="space-y-5">
          {/* Search */}
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="mb-3 flex items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-slate-900">
                {activeList ? activeList.name : "Watchlist"}
              </h2>
              <span className="text-xs text-slate-400">{items.length} symbols</span>
            </div>
            <div ref={searchRef} className="relative">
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
                  placeholder={
                    market.code === "IN" ? "Search TCS, NSE:RELIANCE…" : "Search AAPL, SPY…"
                  }
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-sm outline-none ring-indigo-500/30 focus:bg-white focus:ring-2"
                  autoComplete="off"
                />
                <Button onClick={() => void addSymbol()} disabled={!input.trim()}>
                  Add
                </Button>
              </div>
              {searchOpen && searchHits.length > 0 && (
                <ul className="absolute z-30 mt-2 max-h-64 w-full overflow-auto rounded-xl border border-slate-200 bg-white/95 shadow-2xl backdrop-blur">
                  {searchHits.map((sym) => (
                    <li key={sym}>
                      <button
                        type="button"
                        className="flex w-full items-center justify-between px-4 py-2.5 text-left text-sm hover:bg-indigo-50"
                        onClick={() => void addSymbol(sym)}
                        disabled={owned.has(sym) || busySymbol === sym}
                      >
                        <span className="font-semibold tracking-wide">{sym}</span>
                        <span className="text-xs text-slate-400">
                          {owned.has(sym) ? "On list" : isEtf(sym) ? "ETF" : "Add"}
                        </span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </section>

          {/* AI builder */}
          <section className="rounded-2xl border border-violet-200/80 bg-gradient-to-br from-violet-50 via-white to-cyan-50 p-5 shadow-sm">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-sm font-semibold text-slate-900">AI shortlist builder</h2>
                <p className="text-xs text-slate-500">
                  Style-ranked liquid names — review before acting. Not an order ticket.
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button onClick={runAiBuilder}>Generate</Button>
                {aiSuggestions.length > 0 && (
                  <>
                    <Button variant="secondary" onClick={() => void addAllSuggestions()}>
                      Add to current
                    </Button>
                    <Button variant="secondary" onClick={() => void saveAiAsNamedList()}>
                      Save as named list
                    </Button>
                  </>
                )}
              </div>
            </div>
            <div className="mb-3 flex flex-wrap gap-2">
              {AI_STYLES.map((s) => (
                <button
                  key={s.id}
                  type="button"
                  title={s.hint}
                  onClick={() => setAiStyle(s.id)}
                  className={`rounded-full px-3 py-1 text-xs font-medium transition ${
                    aiStyle === s.id
                      ? "bg-slate-900 text-white shadow"
                      : "bg-white/80 text-slate-600 ring-1 ring-slate-200 hover:ring-indigo-300"
                  }`}
                >
                  {s.label}
                </button>
              ))}
              <select
                className="rounded-full border border-slate-200 bg-white px-2 py-1 text-xs"
                value={aiCount}
                onChange={(e) => setAiCount(Number(e.target.value))}
              >
                {[5, 8, 10].map((n) => (
                  <option key={n} value={n}>
                    {n} names
                  </option>
                ))}
              </select>
            </div>
            {aiSuggestions.length > 0 && (
              <ul className="grid gap-2 sm:grid-cols-2">
                {aiSuggestions.map((s) => (
                  <li
                    key={s.symbol}
                    className="flex items-center justify-between rounded-xl border border-white/80 bg-white/70 px-3 py-2 text-sm shadow-sm"
                  >
                    <div>
                      <span className="font-semibold">{s.symbol}</span>
                      <span className="ml-2 text-xs text-slate-500">{s.reason}</span>
                    </div>
                    <button
                      type="button"
                      className="text-xs font-medium text-indigo-600 hover:underline"
                      onClick={() => void addSymbol(s.symbol)}
                      disabled={owned.has(s.symbol)}
                    >
                      {owned.has(s.symbol) ? "Added" : "Add"}
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>

          {/* Table */}
          <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
            <div className="border-b border-slate-100 px-5 py-3">
              <h2 className="text-sm font-semibold text-slate-900">Market context</h2>
            </div>
            <div className="px-2 pb-2 pt-1">
              {loading ? (
                <div className="flex justify-center py-10">
                  <Spinner />
                </div>
              ) : (
                <Table
                  rows={tableRows}
                  rowKey={(r) => r.item.id}
                  emptyMessage="Empty list — search above or generate an AI shortlist."
                  columns={[
                    {
                      key: "symbol",
                      header: "Symbol",
                      render: (r) => (
                        <button
                          type="button"
                          className={`font-semibold tracking-wide hover:underline ${
                            selected === r.item.symbol ? "text-indigo-700" : "text-slate-900"
                          }`}
                          onClick={() => setSelected(r.item.symbol)}
                        >
                          {r.item.symbol}
                          {isEtf(r.item.symbol) && (
                            <span className="ml-1 rounded bg-indigo-100 px-1 text-[9px] text-indigo-700">
                              ETF
                            </span>
                          )}
                        </button>
                      ),
                    },
                    {
                      key: "last",
                      header: "Last",
                      render: (r) =>
                        r.price != null
                          ? formatMoney(r.price, { currency: r.currency ?? undefined })
                          : r.loading
                            ? "…"
                            : "—",
                    },
                    {
                      key: "chg",
                      header: "Chg %",
                      render: (r) =>
                        r.changePct == null ? (
                          "—"
                        ) : (
                          <span className={r.changePct >= 0 ? "text-emerald-600" : "text-rose-600"}>
                            {r.changePct >= 0 ? "+" : ""}
                            {r.changePct.toFixed(2)}%
                          </span>
                        ),
                    },
                    { key: "sector", header: "Sector", render: (r) => r.sector ?? "—" },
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
                        <div className="flex gap-2 whitespace-nowrap text-xs">
                          <Link
                            to={`/stock/${encodeURIComponent(r.item.symbol)}`}
                            className="font-medium text-indigo-600 hover:underline"
                          >
                            Open
                          </Link>
                          <button
                            type="button"
                            className="text-slate-400 hover:text-rose-600"
                            onClick={() => void removeSymbol(r.item)}
                          >
                            Remove
                          </button>
                        </div>
                      ),
                    },
                  ]}
                />
              )}
            </div>
          </section>

          {selected && langGraph.research && (
            <HoldingsAnalysisCard symbol={selected} accountId={accountId} />
          )}

          <p className="text-center text-[11px] text-slate-400">
            Lists are saved to your account. Quotes and AI shortlists are research inputs — not trade
            instructions.
          </p>
        </div>
      </div>
    </div>
  );
}
