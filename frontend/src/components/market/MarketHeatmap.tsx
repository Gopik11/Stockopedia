import { Link } from "react-router-dom";

export interface HeatmapItem {
  symbol: string;
  name?: string;
  changePct: number;
  weight?: number;
  sector?: string;
}

function cellColor(change: number): string {
  if (change >= 2) return "bg-emerald-600 text-white";
  if (change >= 1) return "bg-emerald-500 text-white";
  if (change >= 0.3) return "bg-emerald-400 text-white";
  if (change > 0) return "bg-emerald-200 text-emerald-900";
  if (change === 0) return "bg-slate-200 text-slate-700";
  if (change > -0.3) return "bg-red-200 text-red-900";
  if (change > -1) return "bg-red-400 text-white";
  if (change > -2) return "bg-red-500 text-white";
  return "bg-red-600 text-white";
}

export function MarketHeatmap({
  items,
  title = "Market Heatmap",
  emptyMessage = "No symbols to display.",
}: {
  items: HeatmapItem[];
  title?: string;
  emptyMessage?: string;
}) {
  if (items.length === 0) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-6 text-center text-sm text-slate-400 shadow-sm">
        {emptyMessage}
      </div>
    );
  }

  const sorted = [...items].sort((a, b) => b.changePct - a.changePct);

  return (
    <div className="nx-panel p-4 sm:p-5">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div><p className="nx-eyebrow">Breadth & momentum</p><h3 className="mt-1 text-sm font-semibold tracking-tight text-[#15213d]">{title}</h3></div>
        <div className="flex items-center gap-2 text-[10px] font-medium text-slate-400">
          <span className="inline-block h-3 w-3 rounded-sm bg-red-500" />
          <span>Down</span>
          <span className="inline-block h-3 w-3 rounded-sm bg-slate-200" />
          <span>Flat</span>
          <span className="inline-block h-3 w-3 rounded-sm bg-emerald-500" />
          <span>Up</span>
        </div>
      </div>
      <div className="grid grid-cols-3 gap-1.5 sm:grid-cols-4 md:grid-cols-6 lg:grid-cols-8">
        {sorted.map((item) => (
          <Link
            key={item.symbol}
            to={`/stock/${encodeURIComponent(item.symbol)}`}
            className={`flex aspect-square flex-col items-center justify-center rounded-xl border border-white/20 p-1.5 text-center shadow-sm transition duration-200 hover:-translate-y-0.5 hover:scale-[1.02] hover:shadow-md hover:ring-2 hover:ring-indigo-300 ${
              cellColor(item.changePct)
            }`}
            title={`${item.symbol}${item.name ? ` · ${item.name}` : ""}: ${item.changePct >= 0 ? "+" : ""}${item.changePct.toFixed(2)}%`}
          >
            <span className="text-[11px] font-bold leading-tight tracking-wide">
              {item.symbol.includes(":") ? item.symbol.split(":")[1] : item.symbol}
            </span>
            <span className="mt-1 text-[10px] font-semibold leading-tight tabular-nums">
              {item.changePct >= 0 ? "+" : ""}
              {item.changePct.toFixed(1)}%
            </span>
          </Link>
        ))}
      </div>
    </div>
  );
}
