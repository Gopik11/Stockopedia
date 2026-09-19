interface MLSignalGaugeProps {
  probabilityUp: number;
  probabilityDown: number;
}

export function MLSignalGauge({ probabilityUp, probabilityDown }: MLSignalGaugeProps) {
  const upPercent = probabilityUp * 100;

  return (
    <div className="space-y-2">
      <div className="flex h-6 overflow-hidden rounded-full bg-slate-100">
        <div className="flex items-center justify-center bg-green-500 text-xs font-semibold text-white" style={{ width: `${upPercent}%` }}>
          {upPercent >= 15 ? `${upPercent.toFixed(0)}%` : ""}
        </div>
        <div
          className="flex items-center justify-center bg-red-500 text-xs font-semibold text-white"
          style={{ width: `${100 - upPercent}%` }}
        >
          {100 - upPercent >= 15 ? `${(100 - upPercent).toFixed(0)}%` : ""}
        </div>
      </div>
      <div className="flex justify-between text-xs text-slate-500">
        <span>Up {(probabilityUp * 100).toFixed(1)}%</span>
        <span>Down {(probabilityDown * 100).toFixed(1)}%</span>
      </div>
    </div>
  );
}
