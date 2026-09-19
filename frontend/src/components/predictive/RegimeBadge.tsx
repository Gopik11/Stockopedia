const REGIME_STYLES: Record<string, string> = {
  momentum: "bg-blue-100 text-blue-700",
  "mean-reversion": "bg-slate-200 text-slate-700",
  "risk-on": "bg-green-100 text-green-700",
  "risk-off": "bg-amber-100 text-amber-700",
  "rate-shock": "bg-orange-100 text-orange-700",
  "liquidity-crisis": "bg-red-100 text-red-700",
};

export function RegimeBadge({ label }: { label: string }) {
  const style = REGIME_STYLES[label] ?? "bg-slate-100 text-slate-600";
  return <span className={`rounded-full px-3 py-1 text-xs font-semibold ${style}`}>{label}</span>;
}
