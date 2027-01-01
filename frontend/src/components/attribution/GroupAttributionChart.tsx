import { useState } from "react";

interface GroupAttributionChartProps {
  data: Record<string, number>;
}

export function GroupAttributionChart({ data }: GroupAttributionChartProps) {
  const [hovered, setHovered] = useState<string | null>(null);
  const entries = Object.entries(data).sort((a, b) => b[1] - a[1]);
  if (entries.length === 0) {
    return <p className="text-sm text-slate-400">No attribution data yet.</p>;
  }

  const maxAbs = Math.max(...entries.map(([, value]) => Math.abs(value)), 0.0001);

  return (
    <div className="space-y-3">
      {entries.map(([group, value]) => {
        const widthPercent = (Math.abs(value) / maxAbs) * 100;
        const isPositive = value >= 0;
        const isHovered = hovered === group;
        return (
          <div
            key={group}
            className="relative flex items-center gap-3 text-sm"
            onMouseEnter={() => setHovered(group)}
            onMouseLeave={() => setHovered(null)}
          >
            <span
              className={`w-32 shrink-0 truncate ${isHovered ? "font-medium text-slate-900" : "text-slate-600"}`}
            >
              {group}
            </span>
            <div className="h-5 flex-1 cursor-crosshair overflow-hidden rounded-lg border border-slate-100 bg-slate-50">
              <div
                className={`h-4 rounded ${isPositive ? "bg-gradient-to-r from-indigo-500 to-cyan-400" : "bg-gradient-to-r from-rose-400 to-red-500"} ${
                  isHovered ? "ring-2 ring-offset-1 ring-slate-400" : ""
                }`}
                style={{ width: `${widthPercent}%` }}
              />
            </div>
            <span className="w-16 shrink-0 text-right text-slate-700">{(value * 100).toFixed(2)}%</span>
            {isHovered && (
              <div className="pointer-events-none absolute left-32 top-full z-10 mt-1 whitespace-nowrap rounded-md bg-slate-900 px-2 py-1 text-[11px] text-white shadow-lg">
                <div className="font-semibold">{group}</div>
                <div className="text-slate-300">{(value * 100).toFixed(2)}%</div>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
