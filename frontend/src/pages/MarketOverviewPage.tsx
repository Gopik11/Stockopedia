import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { MarketHeatmap, type HeatmapItem } from "../components/market/MarketHeatmap";
import { Card } from "../components/ui/Card";
import { StatTile } from "../components/ui/StatTile";
import { Spinner } from "../components/ui/Spinner";
import { useMarket } from "../market/MarketProvider";
import { apiRequest } from "../api/client";

type IndexTile = { symbol: string; name: string; change: number | null; level: number | null };

type Snapshot = {
  market: string;
  indices: IndexTile[];
  sectors: HeatmapItem[];
  movers: HeatmapItem[];
  as_of?: string;
  source?: string;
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

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    apiRequest<Snapshot>("/market/snapshot", { skipAuthRefresh: true })
      .then((data) => {
        if (!cancelled) setSnapshot(data);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || "Could not load live snapshot");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const fallback = market.code === "IN" ? FALLBACK_IN : FALLBACK_US;
  const indices = snapshot?.indices?.length ? snapshot.indices : fallback;
  const sectors = snapshot?.sectors ?? [];
  const movers = snapshot?.movers ?? [];
  const live = Boolean(snapshot && !error);

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Market Overview</h1>
          <p className="mt-1 text-sm text-slate-500">
            {market.name} indices, sector heatmap, and notable movers.
            {live
              ? ` Live EOD from ${snapshot?.source ?? "market data"}.`
              : " Illustrative context until a live feed responds."}{" "}
            Not a recommendation to trade.
          </p>
        </div>
        <Link to="/dashboard" className="text-sm text-brand-600 hover:underline">
          ← Daily Intelligence
        </Link>
      </div>

      {loading && <Spinner />}

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
        {indices.map((idx) => (
          <StatTile
            key={idx.symbol}
            label={idx.name}
            value={idx.level != null ? idx.level.toLocaleString(market.locale, { maximumFractionDigits: 1 }) : "—"}
            hint={
              idx.change != null
                ? `${idx.change >= 0 ? "+" : ""}${idx.change.toFixed(2)}%`
                : "—"
            }
            valueClassName={idx.change != null && idx.change >= 0 ? "text-green-600" : idx.change != null ? "text-red-600" : undefined}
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
        <p className="text-xs text-amber-600">Live snapshot unavailable ({error}). Showing limited fallback.</p>
      )}

      <Card title="How to use this">
        <ul className="space-y-1.5 text-sm text-slate-600">
          <li>• Benchmark for this deployment: {market.benchmark.label}.</li>
          <li>• Exchanges: {market.exchanges.join(", ")} · Currency: {market.currency}.</li>
          <li>• Pair with your holdings for portfolio-specific context.</li>
        </ul>
        <p className="mt-3 text-xs text-slate-400">{market.disclaimer}</p>
      </Card>
    </div>
  );
}
