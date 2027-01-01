import { useRef, useState, type MouseEvent } from "react";

interface ComparisonLineChartProps {
  seriesA: number[];
  seriesB: number[];
  labelA: string;
  labelB: string;
  colorA?: string;
  colorB?: string;
  height?: number;
  labels?: string[];
  valueFormatter?: (value: number) => string;
}

const defaultFormatter = (value: number) => value.toFixed(2);

export function ComparisonLineChart({
  seriesA,
  seriesB,
  labelA,
  labelB,
  colorA = "#2f59c4",
  colorB = "#94a3b8",
  height = 140,
  labels,
  valueFormatter = defaultFormatter,
}: ComparisonLineChartProps) {
  const svgRef = useRef<SVGSVGElement>(null);
  const [hoverIndex, setHoverIndex] = useState<number | null>(null);
  const [tooltipPos, setTooltipPos] = useState<{ x: number; y: number } | null>(null);

  const length = Math.min(seriesA.length, seriesB.length);
  if (length < 2) {
    return <p className="text-sm text-slate-400">Not enough overlapping data to chart yet.</p>;
  }

  const width = 480;
  const combined = [...seriesA.slice(0, length), ...seriesB.slice(0, length)];
  const min = Math.min(...combined);
  const max = Math.max(...combined);
  const range = max - min || 1;

  const toX = (index: number) => (index / (length - 1)) * width;
  const toY = (value: number) => height - ((value - min) / range) * height;

  const toPolyline = (values: number[]) =>
    values.slice(0, length).map((value, index) => `${toX(index)},${toY(value)}`).join(" ");

  function handleMouseMove(event: MouseEvent<SVGSVGElement>) {
    const svg = svgRef.current;
    if (!svg) return;
    const rect = svg.getBoundingClientRect();
    if (rect.width === 0) return;
    const scaleX = width / rect.width;
    const localX = (event.clientX - rect.left) * scaleX;
    const index = Math.max(0, Math.min(length - 1, Math.round((localX / width) * (length - 1))));
    setHoverIndex(index);
    setTooltipPos({ x: event.clientX - rect.left, y: event.clientY - rect.top });
  }

  function handleMouseLeave() {
    setHoverIndex(null);
    setTooltipPos(null);
  }

  const hoverLabel = hoverIndex === null ? null : labels && hoverIndex < labels.length ? labels[hoverIndex] : `Point ${hoverIndex + 1}`;

  return (
    <div className="relative">
      <div className="mb-3 flex flex-wrap items-center gap-4 text-[10px] font-semibold text-slate-500">
        <span className="flex items-center gap-1">
          <span className="inline-block h-2 w-2 rounded-full" style={{ backgroundColor: colorA }} />
          {labelA}
        </span>
        <span className="flex items-center gap-1">
          <span className="inline-block h-2 w-2 rounded-full" style={{ backgroundColor: colorB }} />
          {labelB}
        </span>
      </div>
      <svg
        ref={svgRef}
        viewBox={`0 0 ${width} ${height}`}
        className="w-full cursor-crosshair"
        role="img"
        aria-label="Comparison chart"
        onMouseMove={handleMouseMove}
        onMouseLeave={handleMouseLeave}
      >
        {[25, 50, 75].map((level) => <line key={level} x1={0} y1={(level / 100) * height} x2={width} y2={(level / 100) * height} stroke="#e8edf5" strokeWidth={1} strokeDasharray="3 5" />)}
        <polyline points={toPolyline(seriesA)} fill="none" stroke={colorA} strokeWidth={2.5} strokeLinecap="round" strokeLinejoin="round" />
        <polyline points={toPolyline(seriesB)} fill="none" stroke={colorB} strokeWidth={2.25} strokeLinecap="round" strokeLinejoin="round" />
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
            <circle cx={toX(hoverIndex)} cy={toY(seriesA[hoverIndex])} r={3.5} fill={colorA} stroke="white" strokeWidth={1.5} />
            <circle cx={toX(hoverIndex)} cy={toY(seriesB[hoverIndex])} r={3.5} fill={colorB} stroke="white" strokeWidth={1.5} />
          </g>
        )}
      </svg>
      {hoverIndex !== null && tooltipPos && (
        <div
          className="pointer-events-none absolute z-10 -translate-x-1/2 whitespace-nowrap rounded-md bg-slate-900 px-2 py-1 text-[11px] text-white shadow-lg"
          style={{ left: tooltipPos.x, top: Math.max(0, tooltipPos.y - 50) }}
        >
          <div className="font-semibold">{hoverLabel}</div>
          <div style={{ color: colorA }}>{labelA}: {valueFormatter(seriesA[hoverIndex])}</div>
          <div style={{ color: colorB }}>{labelB}: {valueFormatter(seriesB[hoverIndex])}</div>
        </div>
      )}
    </div>
  );
}
