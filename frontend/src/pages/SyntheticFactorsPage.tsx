import { useEffect, useMemo, useState } from "react";
import { ApiError } from "../api/client";
import { compareSyntheticCompanies, getSyntheticFactorRankings, type SyntheticFactorName, type SyntheticFactorRow, type SyntheticFactorWeights } from "../api/syntheticFactors";
import { Card } from "../components/ui/Card";
import { Spinner } from "../components/ui/Spinner";

const FACTORS: { key: SyntheticFactorName; label: string }[] = [
  { key: "value", label: "Value" }, { key: "quality", label: "Quality" },
  { key: "growth", label: "Growth" }, { key: "financial_strength", label: "Financial strength" },
  { key: "cash_generation", label: "Cash generation" },
];
const DEFAULTS: SyntheticFactorWeights = { value: 1, quality: 1, growth: 1, financial_strength: 1, cash_generation: 1 };
export function SyntheticFactorsPage() {
  const [weights, setWeights] = useState<SyntheticFactorWeights>(DEFAULTS);
  const [rows, setRows] = useState<SyntheticFactorRow[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [comparison, setComparison] = useState<SyntheticFactorRow[]>([]);
  const [sector, setSector] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const load = (next = weights) => {
    setLoading(true); setError("");
    getSyntheticFactorRankings(next, 500).then(r => {
      if (r.simulated_data && r.data_source === "SYNTHETIC") setRows(r.companies);
      else setError("Synthetic provenance validation failed.");
    }).catch(e => setError(e instanceof ApiError && e.status === 401 ? "Sign in to access synthetic research." : e instanceof Error ? e.message : "Unable to load rankings."))
      .finally(() => setLoading(false));
  };
  useEffect(() => { load(DEFAULTS); }, []);
  const sectors = useMemo(() => [...new Set(rows.map(r => r.sector))].sort(), [rows]);
  const visible = rows.filter(r => !sector || r.sector === sector);
  const toggle = (s: string) => setSelected(v => v.includes(s) ? v.filter(x => x !== s) : v.length < 5 ? [...v, s] : v);
  const compare = async () => {
    setBusy(true);
    try { const r = await compareSyntheticCompanies(selected, weights); setComparison(r.simulated_data && r.data_source === "SYNTHETIC" ? r.companies : []); }
    catch (e) { setError(e instanceof Error ? e.message : "Comparison failed."); }
    finally { setBusy(false); }
  };
  return <div className="space-y-5">
    <header><h1 className="text-2xl font-semibold">Synthetic Factor Rankings</h1><p className="text-sm text-slate-500">Schema-v1 weighted factor scores and company comparison.</p><span className="text-xs font-bold text-amber-700">SIMULATED DATA ONLY</span></header>
    <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">Fictional development universe. Scores are relative percentiles, not forecasts, return probabilities or investment recommendations. Synthetic endpoints remain disabled in staging and production.</div>
    <Card title="Factor weights">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">{FACTORS.map(f => <label key={f.key} className="text-sm">{f.label}<input className="mt-1 w-full rounded border p-2" type="number" min="0" max="100" step="0.25" value={weights[f.key]} onChange={e => setWeights(v => ({...v, [f.key]: Math.max(0, Math.min(100, Number(e.target.value)))}))}/></label>)}</div>
      <p className="mt-2 text-xs text-slate-500">Weights are normalized by the API. At least three positively weighted factors must have available data for an overall score.</p>
      <button className="mt-3 rounded bg-slate-900 px-4 py-2 text-sm text-white" onClick={() => load()}>Apply weights</button>
    </Card>
    <Card title="Ranked companies">
      <div className="mb-3 flex flex-wrap items-center gap-3"><label className="text-sm">Sector <select className="ml-2 rounded border p-2" value={sector} onChange={e => setSector(e.target.value)}><option value="">All sectors</option>{sectors.map(s => <option key={s}>{s}</option>)}</select></label><span className="text-xs text-slate-500">{visible.length} companies · select 2–5</span><button disabled={selected.length < 2 || busy} className="rounded bg-slate-900 px-3 py-2 text-sm text-white disabled:opacity-40" onClick={compare}>{busy ? "Comparing…" : "Compare selected"}</button></div>
      {loading ? <div className="flex items-center gap-2"><Spinner/> Loading synthetic rankings…</div> : error ? <p role="alert" className="text-sm text-red-700">{error}</p> : <div className="overflow-x-auto"><table className="w-full min-w-[760px] text-sm"><thead><tr className="border-b text-left"><th className="p-2">Select</th><th className="p-2">Rank</th><th className="p-2">Company</th>{FACTORS.map(f => <th className="p-2" key={f.key}>{f.label}</th>)}<th className="p-2">Overall</th><th className="p-2">Coverage</th><th className="p-2">Evidence</th></tr></thead><tbody>{visible.map(r => <tr className="border-b" key={r.symbol}><td className="p-2"><input type="checkbox" checked={selected.includes(r.symbol)} disabled={!selected.includes(r.symbol) && selected.length >= 5} onChange={() => toggle(r.symbol)}/></td><td className="p-2">{r.rank ?? "—"}</td><td className="p-2"><b>{r.symbol}</b><span className="block text-xs text-slate-500">{r.name}</span></td>{FACTORS.map(f => <td className="p-2 tabular-nums" key={f.key}>{r.factor_scores[f.key]?.toFixed(1) ?? "—"}</td>)}<td className="p-2 font-semibold">{r.overall_score?.toFixed(1) ?? "Unranked"}</td><td className="p-2">{r.factor_coverage}/5</td><td className="p-2"><details><summary className="cursor-pointer text-brand-700">Evidence</summary><div className="min-w-64 space-y-2 py-2 text-xs"><p>FY {r.factor_evidence.financial_year ?? "unknown"} · disclosure {r.factor_evidence.disclosure_complete ? "complete" : "incomplete"}</p>{FACTORS.map(f=><div key={f.key}><b>{f.label}</b>{r.factor_evidence.factor_details[f.key].metrics.map(m=><p key={m.metric}>{m.metric}: {m.value === null ? "unavailable" : m.value.toFixed(3)} · peer percentile {m.peer_percentile === null ? "—" : m.peer_percentile.toFixed(1)}</p>)}</div>)}<p className="font-medium">Risk flags: {r.factor_evidence.risk_flags.length ? r.factor_evidence.risk_flags.join(", ") : "None generated"}</p>{r.factor_evidence.unavailable_metrics.length>0 && <p>Missing metrics: {r.factor_evidence.unavailable_metrics.join(", ")}</p>}</div></details></td></tr>)}</tbody></table></div>}
      <p className="mt-2 text-xs text-slate-500">Scores are calculated against the full synthetic universe before sector filtering.</p>
    </Card>
    {comparison.length > 0 && <Card title="Company comparison"><div className="grid gap-3 md:grid-cols-2 xl:grid-cols-5">{comparison.map(r => <div className="rounded border p-3" key={r.symbol}><b>{r.symbol}</b><p className="text-xs text-slate-500">{r.name}</p><p className="my-2 text-xl font-semibold">{r.overall_score?.toFixed(1) ?? "Unranked"}</p>{FACTORS.map(f => <p className="text-sm" key={f.key}>{f.label}: {r.factor_scores[f.key]?.toFixed(1) ?? "—"}</p>)}</div>)}</div></Card>}
  </div>;
}
