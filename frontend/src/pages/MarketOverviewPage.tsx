import { Link } from "react-router-dom";
import { MarketHeatmap, type HeatmapItem } from "../components/market/MarketHeatmap";
import { Card } from "../components/ui/Card";
import { StatTile } from "../components/ui/StatTile";
import { useMarket } from "../market/MarketProvider";

type IndexTile = { symbol: string; name: string; change: number; level: number };

const US_INDICES: IndexTile[] = [
  { symbol: "SPX", name: "S&P 500", change: 0.42, level: 5721.35 },
  { symbol: "NDX", name: "Nasdaq 100", change: 0.67, level: 20145.2 },
  { symbol: "DJI", name: "Dow Jones", change: 0.18, level: 42580.1 },
  { symbol: "RUT", name: "Russell 2000", change: -0.31, level: 2245.6 },
  { symbol: "VIX", name: "VIX", change: -3.2, level: 14.85 },
];

const IN_INDICES: IndexTile[] = [
  { symbol: "NIFTY", name: "NIFTY 50", change: 0.35, level: 24215.4 },
  { symbol: "SENSEX", name: "Sensex", change: 0.28, level: 79842.1 },
  { symbol: "BANKNIFTY", name: "Bank Nifty", change: 0.51, level: 52110.2 },
  { symbol: "MIDCAP", name: "Nifty Midcap 100", change: -0.18, level: 54820.6 },
  { symbol: "INDIAVIX", name: "India VIX", change: -1.4, level: 12.35 },
];

const US_SECTORS: HeatmapItem[] = [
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

const IN_SECTORS: HeatmapItem[] = [
  { symbol: "NIFTYIT", name: "IT", changePct: 0.72, sector: "IT" },
  { symbol: "NIFTYBANK", name: "Bank", changePct: 0.48, sector: "Bank" },
  { symbol: "NIFTYFMCG", name: "FMCG", changePct: 0.22, sector: "FMCG" },
  { symbol: "NIFTYPHARMA", name: "Pharma", changePct: -0.31, sector: "Pharma" },
  { symbol: "NIFTYAUTO", name: "Auto", changePct: 0.55, sector: "Auto" },
  { symbol: "NIFTYMETAL", name: "Metal", changePct: -0.62, sector: "Metal" },
  { symbol: "NIFTYENERGY", name: "Energy", changePct: 0.18, sector: "Energy" },
  { symbol: "NIFTYREALTY", name: "Realty", changePct: -0.25, sector: "Realty" },
  { symbol: "NIFTYINFRA", name: "Infra", changePct: 0.33, sector: "Infra" },
  { symbol: "NIFTYPSU", name: "PSU Bank", changePct: 0.41, sector: "PSU" },
];

const US_MOVERS: HeatmapItem[] = [
  { symbol: "NVDA", name: "NVIDIA", changePct: 2.15 },
  { symbol: "AAPL", name: "Apple", changePct: 0.85 },
  { symbol: "MSFT", name: "Microsoft", changePct: 0.62 },
  { symbol: "AMZN", name: "Amazon", changePct: 1.12 },
  { symbol: "GOOGL", name: "Alphabet", changePct: 0.48 },
  { symbol: "META", name: "Meta", changePct: 1.35 },
  { symbol: "TSLA", name: "Tesla", changePct: -1.82 },
  { symbol: "AVGO", name: "Broadcom", changePct: 1.55 },
];

const IN_MOVERS: HeatmapItem[] = [
  { symbol: "RELIANCE", name: "Reliance", changePct: 0.85 },
  { symbol: "TCS", name: "TCS", changePct: 0.62 },
  { symbol: "HDFCBANK", name: "HDFC Bank", changePct: 0.41 },
  { symbol: "INFY", name: "Infosys", changePct: 0.55 },
  { symbol: "ICICIBANK", name: "ICICI Bank", changePct: 0.38 },
  { symbol: "SBIN", name: "SBI", changePct: -0.28 },
  { symbol: "BHARTIARTL", name: "Bharti Airtel", changePct: 0.72 },
  { symbol: "ITC", name: "ITC", changePct: -0.15 },
];

export function MarketOverviewPage() {
  const market = useMarket();
  const isIndia = market.code === "IN";
  const indices = isIndia ? IN_INDICES : US_INDICES;
  const sectors = isIndia ? IN_SECTORS : US_SECTORS;
  const movers = isIndia ? IN_MOVERS : US_MOVERS;

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Market Overview</h1>
          <p className="mt-1 text-sm text-slate-500">
            {market.name} indices, sector heatmap, and notable movers. Illustrative context until a live
            feed is connected — not a recommendation to trade.
          </p>
        </div>
        <Link to="/dashboard" className="text-sm text-brand-600 hover:underline">
          ← Daily Intelligence
        </Link>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
        {indices.map((idx) => (
          <StatTile
            key={idx.symbol}
            label={idx.name}
            value={idx.level.toLocaleString(market.locale, { maximumFractionDigits: 1 })}
            hint={`${idx.change >= 0 ? "+" : ""}${idx.change.toFixed(2)}%`}
            valueClassName={idx.change >= 0 ? "text-green-600" : "text-red-600"}
          />
        ))}
      </div>

      <MarketHeatmap items={sectors} title={isIndia ? "Sector snapshot (NSE themes)" : "Sector Heatmap"} />

      <MarketHeatmap items={movers} title="Notable Movers" />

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
