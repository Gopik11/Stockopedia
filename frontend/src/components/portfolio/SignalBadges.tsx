import type { PositionSignals } from "../../api/types";
import { formatNumber } from "../../market/format";

const MOMENTUM_TONE: Record<string, string> = {
  Strengthening: "bg-green-100 text-green-800",
  "Positive, slowing": "bg-green-50 text-green-700",
  Mixed: "bg-slate-100 text-slate-600",
  "Negative, easing": "bg-red-50 text-red-700",
  Weakening: "bg-red-100 text-red-800",
};

const VOL_TONE: Record<string, string> = {
  Calm: "bg-sky-50 text-sky-700",
  Moderate: "bg-slate-100 text-slate-700",
  Elevated: "bg-amber-100 text-amber-800",
  Turbulent: "bg-red-100 text-red-800",
};

const REC_TONE: Record<string, string> = {
  Buy: "bg-green-600 text-white",
  Hold: "bg-slate-600 text-white",
  Sell: "bg-red-600 text-white",
};

function Badge({ tone, label, detail }: { tone: string; label: string; detail: string }) {
  return (
    <span title={detail} className={`inline-block cursor-help whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium ${tone}`}>
      {label}
    </span>
  );
}

/** Scannable badges for one holding; hover any badge for the numbers behind it. */
export function SignalBadges({ signals }: { signals: PositionSignals | undefined }) {
  if (!signals) return <span className="text-xs text-slate-400">—</span>;
  if (!signals.momentum && !signals.volatility && !signals.trend) {
    return <span className="text-xs text-slate-400">Not enough price history</span>;
  }
  const rec = signals.recommendation;
  return (
    <div className="flex max-w-xs flex-wrap gap-1">
      {rec && rec.label !== "Insufficient data" && (
        <Badge
          tone={REC_TONE[rec.label] ?? "bg-slate-200 text-slate-700"}
          label={`${rec.label}${rec.confidence === "low" ? " (low conf.)" : ""}`}
          detail={`${rec.reasons.join(" · ")}\n\n${rec.disclaimer}`}
        />
      )}
      {signals.momentum && <Badge tone={MOMENTUM_TONE[signals.momentum.state]} label={signals.momentum.state} detail={signals.momentum.detail} />}
      {signals.volatility && <Badge tone={VOL_TONE[signals.volatility.band]} label={signals.volatility.band} detail={signals.volatility.detail} />}
      {signals.trend && (
        <Badge
          tone={signals.trend.above ? "bg-emerald-50 text-emerald-700" : "bg-orange-50 text-orange-700"}
          label={signals.trend.above ? "Above 200d" : "Below 200d"}
          detail={signals.trend.detail}
        />
      )}
      {signals.valuation && <Badge tone="bg-violet-50 text-violet-700" label={`P/E ${signals.valuation.state.toLowerCase()}`} detail={signals.valuation.detail} />}
    </div>
  );
}

/** ATR-based expected range: information, not a target. */
export function PriceRangeCell({ signals }: { signals: PositionSignals | undefined }) {
  const range = signals?.range;
  if (!range) return <span className="text-xs text-slate-400">—</span>;
  const fmt = (value: number) => formatNumber(value, { maximumFractionDigits: 2 });
  return (
    <span title={range.detail} className="cursor-help whitespace-nowrap text-xs text-slate-600">
      {fmt(range.low_1d)}–{fmt(range.high_1d)}
      <span className="block text-slate-400">±{range.atr_pct ?? "?"}% / day{range.estimated ? " (est.)" : ""}</span>
    </span>
  );
}
