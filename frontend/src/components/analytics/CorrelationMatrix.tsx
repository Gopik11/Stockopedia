import { useState } from "react";
import type { CorrelationResponse } from "../../api/types";

function cellColor(value: number): string {
  const intensity = Math.round(Math.abs(value) * 100);
  return value >= 0 ? `rgba(37, 99, 235, ${intensity / 100})` : `rgba(220, 38, 38, ${intensity / 100})`;
}

interface HoverCell {
  row: number;
  col: number;
}

export function CorrelationMatrix({ result }: { result: CorrelationResponse | null }) {
  const [hovered, setHovered] = useState<HoverCell | null>(null);

  if (!result) {
    return <p className="text-sm text-slate-400">Run a correlation calculation to see results.</p>;
  }

  return (
    <div className="relative overflow-x-auto">
      <table className="border-collapse text-xs">
        <thead>
          <tr>
            <th />
            {result.symbols.map((symbol, col) => (
              <th
                key={symbol}
                className={`px-2 py-1 font-medium ${
                  hovered?.col === col ? "text-slate-900" : "text-slate-500"
                }`}
              >
                {symbol}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {result.matrix.map((row, i) => (
            <tr key={result.symbols[i]}>
              <th
                className={`px-2 py-1 text-left font-medium ${
                  hovered?.row === i ? "text-slate-900" : "text-slate-500"
                }`}
              >
                {result.symbols[i]}
              </th>
              {row.map((value, j) => {
                const isHovered = hovered?.row === i && hovered?.col === j;
                const isCrosshair = hovered?.row === i || hovered?.col === j;
                return (
                  <td
                    key={result.symbols[j]}
                    className={`relative h-8 w-8 cursor-crosshair text-center text-white ${
                      isHovered ? "ring-2 ring-inset ring-slate-900" : isCrosshair ? "opacity-90" : ""
                    }`}
                    style={{ backgroundColor: cellColor(value) }}
                    onMouseEnter={() => setHovered({ row: i, col: j })}
                    onMouseLeave={() => setHovered(null)}
                  >
                    {value.toFixed(2)}
                    {isHovered && (
                      <div className="pointer-events-none absolute left-1/2 top-full z-10 mt-1 -translate-x-1/2 whitespace-nowrap rounded-md bg-slate-900 px-2 py-1 text-[11px] font-normal text-white shadow-lg">
                        <div className="font-semibold">
                          {result.symbols[i]} × {result.symbols[j]}
                        </div>
                        <div className="text-slate-300">{value.toFixed(4)}</div>
                      </div>
                    )}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
