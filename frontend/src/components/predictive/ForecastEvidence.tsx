import type { ForecastBlock, ForecastHorizon, HorizonModelInfo, HorizonScore } from "../../api/types";

export const HORIZONS: ForecastHorizon[] = [5, 21, 63];
export const RESEARCH_DISCLAIMER = "Research score. Not a prediction you should trade. Not investment advice.";

export function pct(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined) return "—";
  return `${(value * 100).toFixed(digits)}%`;
}

export function signedPct(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined) return "—";
  return `${value > 0 ? "+" : ""}${(value * 100).toFixed(digits)}%`;
}

export function HorizonSwitch({ value, onChange }: { value: ForecastHorizon; onChange: (h: ForecastHorizon) => void }) {
  return (
    <div className="inline-flex rounded-lg border border-slate-300 p-0.5" role="group" aria-label="Horizon">
      {HORIZONS.map((h) => (
        <button
          key={h}
          type="button"
          aria-pressed={h === value}
          onClick={() => onChange(h)}
          className={`rounded-md px-3 py-1 text-sm font-medium ${
            h === value ? "bg-brand-50 text-brand-700" : "text-slate-600"
          }`}
        >
          {h}d
        </button>
      ))}
    </div>
  );
}

export function ResearchBanner({ text = RESEARCH_DISCLAIMER }: { text?: string }) {
  return (
    <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800" role="status">
      {text}
    </div>
  );
}

export function modelFor(block: ForecastBlock | null | undefined, horizon: ForecastHorizon): HorizonModelInfo | null {
  return block?.models.find((m) => m.horizon === horizon) ?? null;
}

export function scoreFor(scores: HorizonScore[] | undefined, horizon: ForecastHorizon): HorizonScore | null {
  return scores?.find((s) => s.horizon === horizon) ?? null;
}

/** Shipped model, its walk-forward hit rate, and the no-edge notice. */
export function ModelEvidence({ info }: { info: HorizonModelInfo | null }) {
  if (!info) {
    return <p className="text-sm text-slate-400">No trained model yet. Training runs on Sundays; scores follow nightly.</p>;
  }
  return (
    <div className="space-y-2 text-sm">
      <p className="text-slate-700">
        Model in use: <span className="font-medium">{info.shipped_label}</span>
        {info.shipped_is_baseline && info.shipped !== "flat" && " — the baseline ships because no model beat it"}
        {" · "}walk-forward sign hit rate <span className="font-medium">{pct(info.sign_hit_rate)}</span>, class hit rate{" "}
        {pct(info.hit_rate)} ({info.test_start}–{info.test_end}, {info.months} months)
      </p>
      {!info.measured_edge && (
        <p className="rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-slate-600" role="note">
          No measured edge versus baseline. Experimental: out of sample this did not beat a coin flip or the momentum
          baseline by more than {pct(info.edge_margin, 0)}.
        </p>
      )}
    </div>
  );
}

export function BaselineTable({ info }: { info: HorizonModelInfo }) {
  return (
    <div className="overflow-x-auto">
      <table className="min-w-full divide-y divide-slate-200 text-sm">
        <thead>
          <tr className="text-left text-slate-500">
            <th className="px-3 py-2 font-medium">Model</th>
            <th className="px-3 py-2 font-medium">Sign hit rate</th>
            <th className="px-3 py-2 font-medium">Class hit rate</th>
            <th className="px-3 py-2 font-medium">MAE (excess)</th>
            <th className="px-3 py-2 font-medium">Long-short, net</th>
            <th className="px-3 py-2 font-medium">Long-only vs SPY, net</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {info.metrics.map((m) => (
            <tr key={m.model} className={m.shipped ? "bg-brand-50" : undefined}>
              <td className="px-3 py-2 text-slate-800">
                {m.label}
                {m.shipped && <span className="ml-2 text-xs font-medium text-brand-700">in use</span>}
              </td>
              <td className="px-3 py-2">{m.model === "flat" ? "50% (by construction)" : pct(m.sign_hit_rate)}</td>
              <td className="px-3 py-2">{pct(m.hit_rate)}</td>
              <td className="px-3 py-2">{pct(m.mae, 2)}</td>
              <td className="px-3 py-2">{m.long_short_net_mean === null ? "—" : signedPct(m.long_short_net_mean)}</td>
              <td className="px-3 py-2">{m.long_only_net_mean === null ? "—" : signedPct(m.long_only_net_mean)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** One horizon's score: expected excess, interval and up/flat/down mix. */
export function ScoreCells({ score }: { score: HorizonScore | null }) {
  if (!score || score.expected_excess === null) {
    return <span className="text-slate-400">{score?.reason ?? "Not scored"}</span>;
  }
  return (
    <span>
      <span className="font-medium text-slate-900">{signedPct(score.expected_excess)}</span>{" "}
      <span className="text-xs text-slate-500">
        [{signedPct(score.interval_low, 1)}, {signedPct(score.interval_high, 1)}] · up {pct(score.p_up, 0)} / flat{" "}
        {pct(score.p_flat, 0)} / down {pct(score.p_down, 0)}
      </span>
      {!score.in_score && score.reason && <span className="block text-xs text-amber-700">Not ranked: {score.reason}</span>}
      {score.in_score && score.reason && <span className="block text-xs text-slate-400">{score.reason}</span>}
    </span>
  );
}
