import { useState } from "react";
import type { MLConfusionMatrix as MLConfusionMatrixData } from "../../api/types";

interface CellProps {
  cellKey: string;
  label: string;
  value: number;
  tone: "positive" | "negative";
  total: number;
  hovered: string | null;
  onHover: (key: string | null) => void;
}

function Cell({ cellKey, label, value, tone, total, hovered, onHover }: CellProps) {
  const toneClasses = tone === "positive" ? "bg-green-50 text-green-700" : "bg-red-50 text-red-700";
  const isHovered = hovered === cellKey;
  const pct = total > 0 ? (value / total) * 100 : 0;

  return (
    <div
      className={`relative cursor-crosshair rounded-lg p-4 text-center ${toneClasses} ${
        isHovered ? "ring-2 ring-offset-1 ring-slate-400" : ""
      }`}
      onMouseEnter={() => onHover(cellKey)}
      onMouseLeave={() => onHover(null)}
    >
      <p className="text-2xl font-semibold">{value}</p>
      <p className="mt-1 text-xs font-medium uppercase tracking-wide">{label}</p>
      {isHovered && (
        <div className="pointer-events-none absolute left-1/2 top-full z-10 mt-1 -translate-x-1/2 whitespace-nowrap rounded-md bg-slate-900 px-2 py-1 text-[11px] font-normal normal-case text-white shadow-lg">
          <div className="font-semibold">{label}</div>
          <div className="text-slate-300">
            {value} call{value === 1 ? "" : "s"} ({pct.toFixed(1)}% of total)
          </div>
        </div>
      )}
    </div>
  );
}

export function MLConfusionMatrix({ matrix }: { matrix: MLConfusionMatrixData }) {
  const [hovered, setHovered] = useState<string | null>(null);
  const total =
    matrix.true_positives + matrix.false_positives + matrix.false_negatives + matrix.true_negatives;

  if (total === 0) {
    return <p className="text-sm text-slate-400">No evaluated ML directional calls yet.</p>;
  }

  return (
    <div className="space-y-2">
      <div className="grid grid-cols-2 gap-2 text-sm">
        <div />
        <p className="text-center text-xs font-medium uppercase tracking-wide text-slate-500">Actual</p>
      </div>
      <div className="grid grid-cols-[auto_1fr_1fr] items-center gap-2">
        <div />
        <p className="text-center text-xs font-medium text-slate-500">Up</p>
        <p className="text-center text-xs font-medium text-slate-500">Down</p>

        <p className="text-xs font-medium text-slate-500">Predicted Up</p>
        <Cell
          cellKey="tp"
          label="True Positive"
          value={matrix.true_positives}
          tone="positive"
          total={total}
          hovered={hovered}
          onHover={setHovered}
        />
        <Cell
          cellKey="fp"
          label="False Positive"
          value={matrix.false_positives}
          tone="negative"
          total={total}
          hovered={hovered}
          onHover={setHovered}
        />

        <p className="text-xs font-medium text-slate-500">Predicted Down</p>
        <Cell
          cellKey="fn"
          label="False Negative"
          value={matrix.false_negatives}
          tone="negative"
          total={total}
          hovered={hovered}
          onHover={setHovered}
        />
        <Cell
          cellKey="tn"
          label="True Negative"
          value={matrix.true_negatives}
          tone="positive"
          total={total}
          hovered={hovered}
          onHover={setHovered}
        />
      </div>
      <p className="text-xs text-slate-500">{total} evaluated ML directional call(s) in this window.</p>
    </div>
  );
}
