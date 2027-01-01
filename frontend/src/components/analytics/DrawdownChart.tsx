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
      {[0.25, 0.5, 0.75].map((level) => <line key={level} x1={0} y1={height * level} x2={width} y2={height * level} stroke="#e8edf5" strokeDasharray="3 5" />)}
      <line x1={0} y1={zeroY} x2={width} y2={zeroY} stroke="#94a3b8" strokeWidth={1.2} strokeDasharray="5 4" />
      <polyline points={points} fill="none" stroke="#e05b73" strokeWidth={2.5} strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
