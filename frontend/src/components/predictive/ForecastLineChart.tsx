import { useRef, useState, type MouseEvent } from "react";

interface ForecastLineChartProps {
  series: number[];
  forecastSeries?: number[];
  color?: string;
  height?: number;
  /** Optional x-axis labels for `series` (e.g. real dates). Falls back to
   * "Point N" / "Forecast +N" when omitted or shorter than the series. */
  labels?: string[];
  /** Formats a y-value for the tooltip and the min/max range labels. */
  valueFormatter?: (value: number) => string;
}

const defaultFormatter = (value: number) => value.toFixed(2);

export function ForecastLineChart({
  series,
  forecastSeries = [],
  color = "#2f59c4",
  height = 100,
  labels,
  valueFormatter = defaultFormatter,
}: ForecastLineChartProps) {
  const combined = [...series, ...forecastSeries];
  const svgRef = useRef<SVGSVGElement>(null);
  const [hoverIndex, setHoverIndex] = useState<number | null>(null);
  const [tooltipPos, setTooltipPos] = useState<{ x: number; y: number } | null>(null);

  if (combined.length < 2) {
    return <p className="text-sm text-slate-400">Not enough data to chart yet.</p>;
  }

  const width = 480;
  const min = Math.min(...combined);
  const max = Math.max(...combined);
  const range = max - min || 1;

  const toX = (index: number) => (index / (combined.length - 1)) * width;
  const toY = (value: number) => height - ((value - min) / range) * height;

  const toPolyline = (values: number[], offset: number) =>
    values.map((value, index) => `${toX(index + offset)},${toY(value)}`).join(" ");

  const historyPoints = toPolyline(series, 0);
  const forecastPoints =
    forecastSeries.length > 0 ? toPolyline([series[series.length - 1], ...forecastSeries], series.length - 1) : "";

  function handleMouseMove(event: MouseEvent<SVGSVGElement>) {
    const svg = svgRef.current;
    if (!svg) return;
    const rect = svg.getBoundingClientRect();
    if (rect.width === 0) return;
    const scaleX = width / rect.width;
    const localX = (event.clientX - rect.left) * scaleX;
    const index = Math.max(
      0,
      Math.min(combined.length - 1, Math.round((localX / width) * (combined.length - 1))),
    );
    setHoverIndex(index);
    setTooltipPos({ x: event.clientX - rect.left, y: event.clientY - rect.top });
  }

  function handleMouseLeave() {
    setHoverIndex(null);
    setTooltipPos(null);
  }

  const isForecastPoint = hoverIndex !== null && hoverIndex >= series.length;
  const hoverLabel =
    hoverIndex === null
      ? null
      : labels && hoverIndex < labels.length
        ? labels[hoverIndex]
        : isForecastPoint
          ? `Forecast +${hoverIndex - series.length + 1}`
          : `Point ${hoverIndex + 1}`;

  return (
    <div className="relative">
      <div className="mb-3 flex justify-between text-[10px] font-medium tabular-nums text-slate-400">
        <span>Max: {valueFormatter(max)}</span>
        <span>Min: {valueFormatter(min)}</span>
      </div>
      <svg
        ref={svgRef}
        viewBox={`0 0 ${width} ${height}`}
        className="w-full cursor-crosshair"
        role="img"
        aria-label="Forecast chart"
        onMouseMove={handleMouseMove}
        onMouseLeave={handleMouseLeave}
      >
        {[25, 50, 75].map((level) => <line key={level} x1={0} y1={(level / 100) * height} x2={width} y2={(level / 100) * height} stroke="#e8edf5" strokeWidth={1} strokeDasharray="3 5" />)}
        <polyline points={historyPoints} fill="none" stroke={color} strokeWidth={2.5} strokeLinecap="round" strokeLinejoin="round" />
        {forecastPoints && (
          <polyline points={forecastPoints} fill="none" stroke={color} strokeWidth={2.5} strokeDasharray="6 5" strokeLinecap="round" strokeLinejoin="round" />
        )}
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
              cy={toY(combined[hoverIndex])}
              r={3.5}
              fill={color}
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
          <div className="font-semibold">{valueFormatter(combined[hoverIndex])}</div>
          <div className="text-slate-300">{hoverLabel}</div>
        </div>
      )}
    </div>
  );
}
