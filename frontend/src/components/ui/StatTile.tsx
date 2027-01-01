interface StatTileProps {
  label: string;
  value: string;
  hint?: string;
  valueClassName?: string;
}

export function StatTile({ label, value, hint, valueClassName }: StatTileProps) {
  return (
    <div className="group relative overflow-hidden rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm transition duration-200 hover:-translate-y-0.5 hover:border-indigo-200 hover:shadow-[0_12px_30px_rgba(39,62,112,.09)] sm:p-5">
      <div className="absolute right-0 top-0 h-16 w-16 rounded-bl-[3rem] bg-gradient-to-bl from-indigo-50/90 to-transparent transition group-hover:from-cyan-50" />
      <div className="relative">
        <p className="text-[10px] font-bold uppercase tracking-[.14em] text-slate-400">{label}</p>
        <p className={`mt-3 break-words text-xl font-semibold tracking-tight tabular-nums sm:text-2xl ${valueClassName ?? "text-[#15213d]"}`}>{value}</p>
        {hint && <p className="mt-2 text-[11px] leading-relaxed text-slate-400">{hint}</p>}
      </div>
      <div className="absolute bottom-0 left-4 right-4 h-px bg-gradient-to-r from-cyan-300/0 via-indigo-300/60 to-cyan-300/0 opacity-0 transition group-hover:opacity-100" />
    </div>
  );
}
