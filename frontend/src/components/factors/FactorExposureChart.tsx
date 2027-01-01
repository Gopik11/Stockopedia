import { useState } from "react";

interface FactorExposureChartProps {
  exposures: Record<string, number>;
}

export function FactorExposureChart({ exposures }: FactorExposureChartProps) {
  const [hovered, setHovered] = useState<string | null>(null);
  const entries = Object.entries(exposures);
  if (entries.length === 0) {
    return <p className="text-sm text-slate-400">Compute factor exposures to see the chart.</p>;
  }

  const maxAbs = Math.max(...entries.map(([, value]) => Math.abs(value)), 0.01);

  return (
    <div className="space-y-3">
      {entries.map(([factor, value]) => {
        const widthPercent = (Math.abs(value) / maxAbs) * 50;
        const isPositive = value >= 0;
        const isHovered = hovered === factor;
        return (
          <div
            key={factor}
            className="relative flex items-center gap-3 text-sm"
            onMouseEnter={() => setHovered(factor)}
            onMouseLeave={() => setHovered(null)}
          >
            <span className={`w-24 shrink-0 ${isHovered ? "font-medium text-slate-900" : "text-slate-600"}`}>
              {factor}
            </span>
            <div className="relative h-5 flex-1 cursor-crosshair overflow-hidden rounded-lg border border-slate-100 bg-slate-50">
              <div className="absolute inset-y-0 left-1/2 w-px bg-slate-300" />
              <div
                className={`absolute inset-y-0 rounded ${isPositive ? "bg-gradient-to-r from-indigo-500 to-cyan-400" : "bg-gradient-to-r from-rose-400 to-red-500"} ${
                  isHovered ? "ring-2 ring-offset-1 ring-slate-400" : ""
                }`}
                style={
                  isPositive
                    ? { left: "50%", width: `${widthPercent}%` }
                    : { right: "50%", width: `${widthPercent}%` }
                }
              />
            </div>
            <span className="w-16 shrink-0 text-right text-slate-700">{value.toFixed(2)}</span>
            {isHovered && (
              <div className="pointer-events-none absolute left-24 top-full z-10 mt-1 whitespace-nowrap rounded-md bg-slate-900 px-2 py-1 text-[11px] text-white shadow-lg">
                <div className="font-semibold">{factor}</div>
                <div className="text-slate-300">{value.toFixed(3)}</div>
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
