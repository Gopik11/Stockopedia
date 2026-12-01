import { Link } from "react-router-dom";
import { MarketHeatmap, type HeatmapItem } from "../components/market/MarketHeatmap";
import { Card } from "../components/ui/Card";
import { StatTile } from "../components/ui/StatTile";

const INDICES = [
  { symbol: "SPX", name: "S&P 500", change: 0.42, level: 5721.35 },
  { symbol: "NDX", name: "Nasdaq 100", change: 0.67, level: 20145.2 },
  { symbol: "DJI", name: "Dow Jones", change: 0.18, level: 42580.1 },
  { symbol: "RUT", name: "Russell 2000", change: -0.31, level: 2245.6 },
  { symbol: "VIX", name: "VIX", change: -3.2, level: 14.85 },
];

const SECTORS: HeatmapItem[] = [
  { symbol: "XLK", name: "Technology", changePct: 0.85, sector: "Tech" },
  { symbol: "XLF", name: "Financials", changePct: 0.42, sector: "Financials" },
  { symbol: "XLV", name: "Health Care", changePct: 0.28, sector: "Health" },
  { symbol: "XLE", name: "Energy", changePct: -0.65, sector: "Energy" },
  { symbol: "XLY", name: "Consumer Disc.", changePct: 0.55, sector: "Cons. Disc." },
  { symbol: "XLP", name: "Consumer Staples", changePct: 0.12, sector: "Staples" },
  { symbol: "XLI", name: "Industrials", changePct: 0.38, sector: "Industrials" },
  { symbol: "XLB", name: "Materials", changePct: -0.22, sector: "Materials" },
  { symbol: "XLRE", name: "Real Estate", changePct: -0.48, sector: "Real Estate" },
  { symbol: "XLU", name: "Utilities", changePct: 0.15, sector: "Utilities" },
  { symbol: "XLC", name: "Communication", changePct: 0.72, sector: "Comm." },
];

const TOP_MOVERS: HeatmapItem[] = [
  { symbol: "NVDA", name: "NVIDIA", changePct: 2.15 },
  { symbol: "AAPL", name: "Apple", changePct: 0.85 },
  { symbol: "MSFT", name: "Microsoft", changePct: 0.62 },
  { symbol: "AMZN", name: "Amazon", changePct: 1.12 },
  { symbol: "GOOGL", name: "Alphabet", changePct: 0.48 },
  { symbol: "META", name: "Meta", changePct: 1.35 },
  { symbol: "TSLA", name: "Tesla", changePct: -1.82 },
  { symbol: "AVGO", name: "Broadcom", changePct: 1.55 },
  { symbol: "JPM", name: "JPMorgan", changePct: 0.35 },
  { symbol: "UNH", name: "UnitedHealth", changePct: -0.72 },
  { symbol: "V", name: "Visa", changePct: 0.28 },
  { symbol: "XOM", name: "Exxon", changePct: -0.45 },
];

export function MarketOverviewPage() {
  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Market Overview</h1>
          <p className="mt-1 text-sm text-slate-500">
            Indices, sector heatmap, and notable movers. Illustrative data until live feed is connected.
          </p>
        </div>
        <Link to="/dashboard" className="text-sm text-brand-600 hover:underline">
          ← Daily Intelligence
        </Link>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
        {INDICES.map((idx) => (
          <StatTile
            key={idx.symbol}
            label={idx.name}
            value={idx.level.toLocaleString(undefined, { maximumFractionDigits: 1 })}
            hint={`${idx.change >= 0 ? "+" : ""}${idx.change.toFixed(2)}%`}
            valueClassName={idx.change >= 0 ? "text-green-600" : "text-red-600"}
          />
        ))}
      </div>

      <MarketHeatmap items={SECTORS} title="Sector Heatmap" />

      <MarketHeatmap items={TOP_MOVERS} title="Notable Movers" />

      <Card title="How to use this">
        <ul className="space-y-1.5 text-sm text-slate-600">
          <li>• Click any symbol to open its detailed view (historical prices, financials, outlook).</li>
          <li>• Green cells show relative strength; red cells show relative weakness.</li>
          <li>• Pair with Daily Intelligence for portfolio-specific attention items.</li>
        </ul>
        <p className="mt-3 text-xs text-slate-400">
          Descriptive market context only. Not investment advice.
        </p>
      </Card>
    </div>
  );
}
