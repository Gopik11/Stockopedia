import { useEffect, useMemo, useState } from "react";
import { ApiError } from "../api/client";
import {
  compareSyntheticCompanies,
  getSyntheticFactorRankings,
  type SyntheticFactorName,
  type SyntheticFactorRow,
} from "../api/syntheticFactors";
import { Card } from "../components/ui/Card";
import { Spinner } from "../components/ui/Spinner";

const FACTORS: { key: SyntheticFactorName; label: string; description: string }[] = [
  { key: "value", label: "Value", description: "P/E, P/B and free-cash-flow yield" },
  { key: "quality", label: "Quality", description: "ROE, ROCE and operating margins" },
  { key: "growth", label: "Growth", description: "Revenue and earnings growth" },
  { key: "financial_strength", label: "Financial strength", description: "Debt/equity and current ratio" },
  { key: "cash_generation", label: "Cash generation", description: "FCF yield and operating-cash conversion" },
];
const pct = (value: number | null | undefined) =>
  value == null || !Number.isFinite(value) ? "—" : `${value.toFixed(1)} / 100`;
const ratio = (value: number | null | undefined) =>
  value == null || !Number.isFinite(value) ? "—" : value.toFixed(2);
const money = (value: number | null | undefined) =>
  value == null || !Number.isFinite(value) ? "—" :
    new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 }).format(value);

function ScoreBar({ score }: { score: number | null }) {
  return score == null ? <span className="text-slate-400">Insufficient data</span> :
    <div className="flex min-w-24 items-center gap-2">
      <div className="h-2 flex-1 overflow-hidden rounded bg-slate-100">
        <div className="h-full rounded bg-indigo-600" style={{ width: `${score}%` }} />
      </div>
      <span className="w-10 text-right text-xs tabular-nums">{score.toFixed(0)}</span>
    </div>;
}

export function SyntheticFactorsPage() {
  const [rows, setRows] = useState<SyntheticFactorRow[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [comparison, setComparison] = useState<SyntheticFactorRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [comparing, setComparing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [compareError, setCompareError] = useState<string | null>(null);
  const [sector, setSector] = useState("");
  const [sortBy, setSortBy] = useState<"rank" | "value" | "quality" | "growth" | "financial_strength" | "cash_generation">("rank");

  useEffect(() => {
    let active = true;
    setLoading(true);
    getSyntheticFactorRankings(500).then((result) => {
      if (!active) return;
      if (result.simulated_data !== true || result.data_source !== "SYNTHETIC") {
        setError("Synthetic provenance validation failed. Results were not displayed.");
        setRows([]);
      } else setRows(result.companies);
    }).catch((err: unknown) => {
      if (!active) return;
      setRows([]);
      setError(err instanceof ApiError && err.status === 401
        ? "Sign in to access the synthetic factor workspace."
        : err instanceof ApiError && err.status === 404
          ? "Synthetic research is disabled in this environment."
          : err instanceof Error ? err.message : "Could not load factor rankings.");
    }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  const displayed = useMemo(() => rows.filter((row) => !sector || row.sector === sector)
    .sort((a, b) => {
      if (sortBy === "rank") return (a.rank ?? 9999) - (b.rank ?? 9999);
      return (b.factor_scores[sortBy] ?? -1) - (a.factor_scores[sortBy] ?? -1);
    }), [rows, sector, sortBy]);
  const sectors = useMemo(() => [...new Set(rows.map((r) => r.sector))].sort(), [rows]);

  const toggle = (symbol: string) => setSelected((current) =>
    current.includes(symbol) ? current.filter((s) => s !== symbol) :
      current.length < 5 ? [...current, symbol] : current
  );
  const runComparison = async () => {
    if (selected.length < 2) return;
    setComparing(true);
    setCompareError(null);
    setComparison([]);
    try {
      const result = await compareSyntheticCompanies(selected);
      if (result.simulated_data !== true || result.data_source !== "SYNTHETIC") {
        setCompareError("Synthetic provenance validation failed.");
      } else setComparison(result.companies);
    } catch (err) {
      setCompareError(err instanceof Error ? err.message : "Comparison failed.");
    } finally { setComparing(false); }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Synthetic Factor Rankings</h1>
          <p className="mt-1 text-sm text-slate-500">Relative factor strength and side-by-side company comparison.</p>
        </div>
        <span className="rounded-full border border-amber-300 bg-amber-50 px-2.5 py-1 text-xs font-bold text-amber-800">SIMULATED DATA</span>
      </div>
      <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
        Fictional development universe only. Scores are relative percentile ranks, not expected returns, probabilities,
        forecasts or investment recommendations. Companies need at least three of five factor scores to receive an overall rank.
      </div>
      <Card title="How the factor model works">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {FACTORS.map((factor) => <div key={factor.key} className="rounded-lg border border-slate-200 p-3">
            <p className="text-sm font-semibold text-slate-800">{factor.label}</p>
            <p className="mt-1 text-xs text-slate-500">{factor.description}</p>
            <p className="mt-2 text-xs text-slate-400">Equal-weight metrics · 0–100 percentile</p>
          </div>)}
        </div>
        <p className="mt-3 text-xs text-slate-500">Each factor is the average percentile of its available metrics. Overall score equally averages available factors. Missing observations are excluded, and factor coverage is shown for every company.</p>
      </Card>
      <Card title="Ranked companies">
        <div className="mb-4 flex flex-wrap items-end gap-3">
          <label className="text-xs font-medium text-slate-600">Sector
            <select className="mt-1 block rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm" value={sector} onChange={(e) => setSector(e.target.value)}>
              <option value="">All sectors</option>{sectors.map((s) => <option key={s}>{s}</option>)}
            </select>
          </label>
          <label className="text-xs font-medium text-slate-600">Sort by
            <select className="mt-1 block rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm" value={sortBy} onChange={(e) => setSortBy(e.target.value as typeof sortBy)}>
              <option value="rank">Overall rank</option>
              {FACTORS.map((f) => <option key={f.key} value={f.key}>{f.label}</option>)}
            </select>
          </label>
          <span className="text-xs text-slate-500">{displayed.length} companies · select 2–5 to compare</span>
          <button disabled={selected.length < 2 || comparing} onClick={runComparison} className="ml-auto rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white disabled:opacity-40">
            {comparing ? "Comparing…" : `Compare selected (${selected.length})`}
          </button>
        </div>
        {loading && <div className="flex items-center gap-2 py-6 text-sm text-slate-500"><Spinner /> Calculating relative factor scores…</div>}
        {error && <p role="alert" className="py-4 text-sm text-red-700">{error}</p>}
        {!loading && !error && <div className="overflow-x-auto">
          <table className="w-full min-w-[900px] text-left text-sm">
            <thead><tr className="border-b border-slate-200 text-xs text-slate-500">
              <th className="p-2">Compare</th><th className="p-2">Rank</th><th className="p-2">Company</th>
              {FACTORS.map((f) => <th key={f.key} className="min-w-32 p-2">{f.label}</th>)}
              <th className="p-2">Overall</th><th className="p-2">Coverage</th>
            </tr></thead>
            <tbody>{displayed.map((row) => <tr key={row.symbol} className="border-b border-slate-100 align-middle">
              <td className="p-2"><input aria-label={`Compare ${row.symbol}`} type="checkbox" checked={selected.includes(row.symbol)} onChange={() => toggle(row.symbol)} disabled={!selected.includes(row.symbol) && selected.length >= 5} /></td>
              <td className="p-2 tabular-nums">{row.rank ?? "—"}</td>
              <td className="p-2"><span className="font-semibold">{row.symbol}</span><span className="block text-xs text-slate-500">{row.name}</span></td>
              {FACTORS.map((f) => <td key={f.key} className="p-2"><ScoreBar score={row.factor_scores[f.key]} /></td>)}
              <td className="p-2 font-semibold tabular-nums">{pct(row.overall_score)}</td>
              <td className="p-2 text-xs text-slate-500">{row.factor_coverage}/5</td>
            </tr>)}</tbody>
          </table>
        </div>}
        <p className="mt-3 text-xs text-slate-400">Ranking is calculated across the complete synthetic universe; sector filtering changes the view, not the reference population.</p>
      </Card>
      {compareError && <p role="alert" className="text-sm text-red-700">{compareError}</p>}
      {comparison.length > 0 && <Card title="Company comparison">
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-5">
          {comparison.map((row) => <div key={row.symbol} className="rounded-lg border border-slate-200 p-3">
            <p className="font-semibold">{row.symbol}</p><p className="text-xs text-slate-500">{row.name}</p>
            <p className="mt-2 text-xl font-semibold">{row.overall_score == null ? "Unranked" : row.overall_score.toFixed(1)}</p>
            <p className="text-xs text-slate-500">Overall · rank {row.rank ?? "—"} · coverage {row.factor_coverage}/5</p>
            {FACTORS.map((f) => <div key={f.key} className="mt-3">
              <div className="mb-1 flex justify-between text-xs"><span>{f.label}</span><span>{row.factor_scores[f.key] == null ? "—" : row.factor_scores[f.key]}</span></div>
              <ScoreBar score={row.factor_scores[f.key]} />
            </div>)}
            <div className="mt-3 border-t border-slate-100 pt-2 text-xs text-slate-600">
              <p>P/E {ratio(row.ratios.pe)} · ROE {row.ratios.roe == null ? "—" : (row.ratios.roe * 100).toFixed(1) + "%"}</p>
              <p>Revenue growth {row.ratios.revenue_growth == null ? "—" : (row.ratios.revenue_growth * 100).toFixed(1) + "%"}</p>
              <p>Debt/equity {ratio(row.ratios.debt_equity)}</p>
              <p>Net profit {money(row.financials.net_profit)}</p>
            </div>
          </div>)}
        </div>
      </Card>}
    </div>
  );
}
