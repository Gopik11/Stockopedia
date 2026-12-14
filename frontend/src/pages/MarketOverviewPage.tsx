import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { MarketHeatmap, type HeatmapItem } from "../components/market/MarketHeatmap";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { StatTile } from "../components/ui/StatTile";
import { Spinner } from "../components/ui/Spinner";
import { useMarket } from "../market/MarketProvider";

type IndexTile = { symbol: string; name: string; change: number | null; level: number | null; as_of?: string | null };

type Snapshot = {
  market: string;
  indices: IndexTile[];
  sectors: HeatmapItem[];
  movers: HeatmapItem[];
  as_of?: string;
  source?: string;
  delay?: string;
};

const FALLBACK_US: IndexTile[] = [
  { symbol: "SPX", name: "S&P 500", change: null, level: null },
  { symbol: "NDX", name: "Nasdaq 100", change: null, level: null },
  { symbol: "DJI", name: "Dow Jones", change: null, level: null },
];

const FALLBACK_IN: IndexTile[] = [
  { symbol: "NIFTY", name: "NIFTY 50", change: null, level: null },
  { symbol: "SENSEX", name: "Sensex", change: null, level: null },
];

export function MarketOverviewPage() {
  const market = useMarket();
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 12000);
    // Public snapshot. Do not send the session token — a stale refresh must not stall this page.
    const base = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");
    const url = base ? `${base}/market/snapshot` : "/api/market/snapshot";
    fetch(url, { signal: controller.signal, headers: { Accept: "application/json" } })
      .then(async (response) => {
        if (!response.ok) throw new Error(`Snapshot ${response.status}`);
        return (await response.json()) as Snapshot;
      })
      .then((data) => {
        if (!cancelled) {
          setSnapshot(data);
          setError(null);
        }
      })
      .catch((err) => {
        if (cancelled) return;
        const aborted = err instanceof DOMException && err.name === "AbortError";
        setError(aborted ? "Snapshot timed out — try again" : err instanceof Error ? err.message : "Could not load live snapshot");
      })
      .finally(() => {
        window.clearTimeout(timer);
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
      controller.abort();
    };
  }, []);

  useEffect(() => load(), [load]);

  const fallback = market.code === "IN" ? FALLBACK_IN : FALLBACK_US;
  const indices = snapshot?.indices?.length ? snapshot.indices : fallback;
  const sectors = snapshot?.sectors ?? [];
  const movers = snapshot?.movers ?? [];
  const live = Boolean(snapshot && !error);
  const asOf = snapshot?.as_of;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Market Overview</h1>
          <p className="mt-1 text-sm text-slate-500">
            {market.name} indices, sector heatmap, and notable movers — inputs for research and portfolio
            context, not a trade order ticket.
          </p>
          <p className="mt-1 text-xs text-slate-400">
            {live
              ? `Source: ${snapshot?.source ?? "market data"} · As of: ${asOf ?? "latest EOD"}${snapshot?.delay ? ` · ${snapshot.delay}` : ""}`
              : loading
                ? "Loading latest EOD snapshot…"
                : "Live feed unavailable — showing limited fallback tiles."}
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Button variant="secondary" onClick={() => load()} disabled={loading}>
            {loading ? "Refreshing…" : "Refresh"}
          </Button>
          <Link to="/dashboard" className="text-sm text-brand-600 hover:underline">
            ← Daily Intelligence
          </Link>
        </div>
      </div>

      {loading && !snapshot && (
        <div className="flex items-center gap-2 text-sm text-slate-500">
          <Spinner /> Loading market snapshot…
        </div>
      )}

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
        {indices.map((idx) => (
          <StatTile
            key={idx.symbol}
            label={idx.name}
            value={idx.level != null ? idx.level.toLocaleString(market.locale, { maximumFractionDigits: 1 }) : "—"}
            hint={
              idx.change != null
                ? `${idx.change >= 0 ? "+" : ""}${idx.change.toFixed(2)}%${idx.as_of || asOf ? ` · ${idx.as_of || asOf}` : ""}`
                : "—"
            }
            valueClassName={
              idx.change != null && idx.change >= 0
                ? "text-green-600"
                : idx.change != null
                  ? "text-red-600"
                  : undefined
            }
          />
        ))}
      </div>

      <MarketHeatmap
        items={sectors}
        title={market.code === "IN" ? "Sector snapshot (NSE themes)" : "Sector Heatmap"}
        emptyMessage={loading ? "Loading sectors…" : "No sector data available."}
      />

      <MarketHeatmap
        items={movers}
        title="Notable Movers"
        emptyMessage={loading ? "Loading movers…" : "No mover data available."}
      />

      {error && (
        <p className="text-xs text-amber-700">
          Live snapshot issue: {error}. Values without a live feed show as unavailable — we do not invent moves.{" "}
          <button type="button" className="underline" onClick={() => load()}>
            Retry
          </button>
        </p>
      )}

      <Card title="How to use this">
        <ul className="space-y-1.5 text-sm text-slate-600">
          <li>• Benchmark for this deployment: {market.benchmark.label}.</li>
          <li>• Exchanges: {market.exchanges.join(", ")} · Currency: {market.currency}.</li>
          <li>• Pair with holdings and signals for research — decisions remain yours.</li>
        </ul>
        <p className="mt-3 text-xs text-slate-400">{market.disclaimer}</p>
      </Card>
    </div>
  );
}
