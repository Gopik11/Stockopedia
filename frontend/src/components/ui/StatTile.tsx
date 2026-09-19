interface StatTileProps {
  label: string;
  value: string;
  hint?: string;
  valueClassName?: string;
}

export function StatTile({ label, value, hint, valueClassName }: StatTileProps) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
      <p className={`mt-2 text-2xl font-semibold ${valueClassName ?? "text-slate-900"}`}>{value}</p>
      {hint && <p className="mt-1 text-xs text-slate-400">{hint}</p>}
    </div>
  );
}
