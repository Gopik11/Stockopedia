import { useMemo, useState } from "react";
import type { PositionMarketData } from "../../api/types";
import { Card } from "../ui/Card";
import { HoldingsAnalysisCard } from "./HoldingsAnalysisCard";

interface Props {
  positions: PositionMarketData[];
  accountId: number | null;
}

/** One-click LangGraph holdings analysis for the largest open holdings (or
 * any typed symbol). The caller decides whether the user may see it. */
export function FocusAnalysisCard({ positions, accountId }: Props) {
  const [symbol, setSymbol] = useState("");
  const largest = useMemo(
    () =>
      positions
        .filter((p) => p.quantity !== 0)
        .sort((a, b) => (b.current_value ?? 0) - (a.current_value ?? 0))
        .slice(0, 5)
        .map((p) => p.symbol),
    [positions],
  );

  return (
    <Card title="Focus analysis">
      <div className="mb-3 flex flex-wrap items-center gap-2">
        {largest.length > 0 && <span className="text-sm text-slate-600">Largest holdings:</span>}
        {largest.map((s) => (
          <button
            key={s}
            type="button"
            aria-pressed={symbol === s}
            onClick={() => setSymbol(s)}
            className={`rounded-full border px-3 py-1 text-xs font-medium ${
              symbol === s ? "border-brand-600 bg-brand-50 text-brand-700" : "border-slate-300 text-slate-600"
            }`}
          >
            {s}
          </button>
        ))}
        <input
          type="text"
          aria-label="Symbol to analyse"
          placeholder="Or type a symbol"
          value={symbol}
          onChange={(e) => setSymbol(e.target.value.toUpperCase())}
          className="w-36 rounded border border-slate-300 px-2 py-1 text-sm"
        />
      </div>
      {symbol.trim() ? (
        <HoldingsAnalysisCard symbol={symbol.trim()} accountId={accountId} />
      ) : (
        <p className="text-sm text-slate-400">Pick a holding or type a symbol to see its current conditions.</p>
      )}
    </Card>
  );
}
