import type { SymbolMeta } from "../../hooks/useMarketStream";

interface PriceTickerProps {
  prices: Record<string, number>;
  meta: Record<string, SymbolMeta>;
}

const timeFormatter = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/New_York",
  month: "short",
  day: "numeric",
  hour: "numeric",
  minute: "2-digit",
  second: "2-digit",
  timeZoneName: "short",
});

function formatExchangeTime(iso: string): string {
  return timeFormatter.format(new Date(iso));
}

export function PriceTicker({ prices, meta }: PriceTickerProps) {
  const entries = Object.entries(prices).sort(([a], [b]) => a.localeCompare(b));
  if (entries.length === 0) {
    return <p className="text-sm text-slate-400">Waiting for the first price tick…</p>;
  }

  return (
    <div className="flex flex-wrap gap-4">
      {entries.map(([symbol, price]) => {
        const symbolMeta = meta[symbol];
        return (
          <div key={symbol} className="rounded-lg border border-slate-200 bg-white px-4 py-2 shadow-sm">
            <div className="flex items-center justify-between gap-3">
              <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                {symbol}
                {symbolMeta && <span className="ml-1 font-normal normal-case text-slate-400">· {symbolMeta.exchange}</span>}
              </p>
              {symbolMeta && (
                <span
                  className={`text-[10px] font-medium ${symbolMeta.marketOpen ? "text-green-600" : "text-slate-400"}`}
                >
                  {symbolMeta.marketOpen ? "● Market Open" : "○ Market Closed"}
                </span>
              )}
            </div>
            <p className="text-lg font-semibold text-slate-900">${price.toFixed(2)}</p>
            {symbolMeta && (
              <p className="text-[11px] text-slate-400">As of {formatExchangeTime(symbolMeta.lastUpdated)}</p>
            )}
          </div>
        );
      })}
    </div>
  );
}
