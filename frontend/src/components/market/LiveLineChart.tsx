import { useRef, useState, type MouseEvent } from "react";
import type { PricePoint } from "../../hooks/useMarketStream";

interface LiveLineChartProps {
  symbol: string;
  points: PricePoint[];
}

const timeFormatter = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/New_York",
  hour: "numeric",
  minute: "2-digit",
  second: "2-digit",
  timeZoneName: "short",
});

export function LiveLineChart({ symbol, points }: LiveLineChartProps) {
  const svgRef = useRef<SVGSVGElement>(null);
  const [hoverIndex, setHoverIndex] = useState<number | null>(null);
  const [tooltipPos, setTooltipPos] = useState<{ x: number; y: number } | null>(null);

  if (points.length < 2) {
    return <p className="text-sm text-slate-400">Waiting for enough ticks to chart {symbol}…</p>;
  }

  const width = 400;
  const height = 100;
  const prices = points.map((p) => p.price);
  const min = Math.min(...prices);
  const max = Math.max(...prices);
  const range = max - min || 1;

  const toX = (index: number) => (index / (points.length - 1)) * width;
  const toY = (price: number) => height - ((price - min) / range) * height;

  const polylinePoints = points.map((point, index) => `${toX(index)},${toY(point.price)}`).join(" ");

  const latest = points[points.length - 1].price;
  const first = points[0].price;
  const isUp = latest >= first;
  const lineColor = isUp ? "#16a34a" : "#dc2626";
  // The line above is always rescaled to fill the chart's height between `min`
  // and `max`, so a 0.3% wiggle draws exactly as dramatically as a 30% one —
  // this is the actual scale of that wiggle, shown as text so it isn't lost.
  const rangePct = min > 0 ? (range / min) * 100 : 0;

  function handleMouseMove(event: MouseEvent<SVGSVGElement>) {
    const svg = svgRef.current;
    if (!svg) return;
    const rect = svg.getBoundingClientRect();
    if (rect.width === 0) return;
    const scaleX = width / rect.width;
    const localX = (event.clientX - rect.left) * scaleX;
    const index = Math.max(0, Math.min(points.length - 1, Math.round((localX / width) * (points.length - 1))));
    setHoverIndex(index);
    setTooltipPos({ x: event.clientX - rect.left, y: event.clientY - rect.top });
  }

  function handleMouseLeave() {
    setHoverIndex(null);
    setTooltipPos(null);
  }

  return (
    <div>
      <div className="mb-1 flex items-center justify-between text-sm">
        <span className="font-medium text-slate-700">{symbol}</span>
        <span className={isUp ? "text-green-600" : "text-red-600"}>${latest.toFixed(2)}</span>
      </div>
      <div className="mb-1 flex justify-between text-[11px] text-slate-400">
        <span>Max: ${max.toFixed(2)}</span>
        <span>Min: ${min.toFixed(2)}</span>
      </div>
      <div className="relative">
        <svg
          ref={svgRef}
          viewBox={`0 0 ${width} ${height}`}
          className="w-full cursor-crosshair"
          role="img"
          aria-label={`${symbol} live price`}
          onMouseMove={handleMouseMove}
          onMouseLeave={handleMouseLeave}
        >
          <polyline points={polylinePoints} fill="none" stroke={lineColor} strokeWidth={2} />
          {hoverIndex !== null && (
            <g>
              <line
                x1={toX(hoverIndex)}
                y1={0}
                x2={toX(hoverIndex)}
                y2={height}
                stroke="#94a3b8"
                strokeWidth={1}
                strokeDasharray="3 3"
              />
              <circle
                cx={toX(hoverIndex)}
                cy={toY(points[hoverIndex].price)}
                r={3.5}
                fill={lineColor}
                stroke="white"
                strokeWidth={1.5}
              />
            </g>
          )}
        </svg>
        {hoverIndex !== null && tooltipPos && (
          <div
            className="pointer-events-none absolute z-10 -translate-x-1/2 whitespace-nowrap rounded-md bg-slate-900 px-2 py-1 text-[11px] text-white shadow-lg"
            style={{ left: tooltipPos.x, top: Math.max(0, tooltipPos.y - 40) }}
          >
            <div className="font-semibold">${points[hoverIndex].price.toFixed(2)}</div>
            <div className="text-slate-300">{timeFormatter.format(new Date(points[hoverIndex].timestamp))}</div>
          </div>
        )}
      </div>
      <div className="mt-1 flex items-center justify-between text-[11px] text-slate-400">
        <span>Range: {rangePct.toFixed(2)}%</span>
        <span>As of {timeFormatter.format(new Date(points[points.length - 1].timestamp))}</span>
      </div>
    </div>
  );
}
