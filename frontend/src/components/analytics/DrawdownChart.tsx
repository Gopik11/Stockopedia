interface DrawdownChartProps {
  series: number[];
}

export function DrawdownChart({ series }: DrawdownChartProps) {
  if (series.length === 0) {
    return <p className="text-sm text-slate-400">No drawdown data yet.</p>;
  }

  const width = 480;
  const height = 160;
  const min = Math.min(...series);
  const max = Math.max(...series, 0);
  const range = max - min || 1;
  const zeroY = height - ((0 - min) / range) * height;

  const points = series
    .map((value, index) => {
      const x = (index / (series.length - 1 || 1)) * width;
      const y = height - ((value - min) / range) * height;
      return `${x},${y}`;
    })
    .join(" ");

  return (
    <svg viewBox={`0 0 ${width} ${height}`} className="w-full" role="img" aria-label="Drawdown over time">
      <line x1={0} y1={zeroY} x2={width} y2={zeroY} stroke="#cbd5e1" strokeDasharray="4 4" />
      <polyline points={points} fill="none" stroke="#dc2626" strokeWidth={2} />
    </svg>
  );
}
