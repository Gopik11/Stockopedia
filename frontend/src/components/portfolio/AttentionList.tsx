import type { PortfolioSignalsResponse } from "../../api/types";
import { Card } from "../ui/Card";

const SEVERITY_TONE: Record<string, string> = {
  high: "border-red-200 bg-red-50 text-red-800",
  warn: "border-amber-200 bg-amber-50 text-amber-800",
  info: "border-sky-200 bg-sky-50 text-sky-800",
};

/** What deserves a look today: concentration, drawdowns, momentum shifts,
 * volatility spikes and missing/stale data — each with its numbers. */
export function AttentionList({ signals }: { signals: PortfolioSignalsResponse | null }) {
  if (!signals) return null;
  const regime = signals.market_regime;
  return (
    <Card title="Attention list">
      {regime && (
        <p className="mb-3 text-sm text-slate-600" title={regime.detail}>
          Market: <strong className={regime.risk_on ? "text-green-700" : "text-red-700"}>{regime.state}</strong> — {regime.detail}
        </p>
      )}
      {signals.attention.length === 0 ? (
        <p className="text-sm text-slate-500">Nothing needs attention right now.</p>
      ) : (
        <ul className="space-y-2">
          {signals.attention.map((item, i) => (
            <li key={`${item.symbol}-${item.title}-${i}`} className={`rounded-lg border px-3 py-2 text-sm ${SEVERITY_TONE[item.severity]}`}>
              <span className="font-semibold">{item.symbol}</span> · {item.title}
              <span className="block text-xs opacity-90">{item.detail}</span>
            </li>
          ))}
        </ul>
      )}
      <p className="mt-3 text-xs text-slate-400">{signals.disclaimer}</p>
    </Card>
  );
}
