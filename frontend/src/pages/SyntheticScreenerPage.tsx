import { useEffect, useState } from "react";
import { ApiError } from "../api/client";
import {
  screenSyntheticCompanies,
  type SyntheticScreenerRow,
} from "../api/syntheticScreener";
import { Card } from "../components/ui/Card";
import { Spinner } from "../components/ui/Spinner";
import { Table, type Column } from "../components/ui/Table";

const sectors = [
  "Banking", "Financial Services", "Information Technology", "Pharmaceuticals",
  "Automotive", "Consumer Goods", "Energy", "Infrastructure",
  "Telecommunications", "Manufacturing", "Healthcare", "Retail",
];
const pct = (value: number | null | undefined) =>
  value == null || !Number.isFinite(value) ? "—" : `${(value * 100).toFixed(1)}%`;
const ratio = (value: number | null | undefined) =>
  value == null || !Number.isFinite(value) ? "—" : value.toFixed(2);
const money = (value: number | null | undefined) =>
  value == null || !Number.isFinite(value) ? "—" :
    new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 }).format(value);

const columns: Column<SyntheticScreenerRow>[] = [
  { key: "symbol", header: "Company", render: (r) => <><strong>{r.symbol}</strong><span className="block text-xs text-slate-500">{r.name}</span></> },
  { key: "sector", header: "Sector", render: (r) => r.sector },
  { key: "pe", header: "P/E", render: (r) => ratio(r.ratios.pe) },
  { key: "roe", header: "ROE", render: (r) => pct(r.ratios.roe) },
  { key: "growth", header: "Revenue growth", render: (r) => pct(r.ratios.revenue_growth) },
  { key: "de", header: "Debt / equity", render: (r) => ratio(r.ratios.debt_equity) },
  { key: "fcf", header: "FCF yield", render: (r) => pct(r.ratios.free_cash_flow_yield) },
  { key: "profit", header: "Net profit", render: (r) => money(r.net_profit) },
  { key: "cash", header: "Operating CF", render: (r) => money(r.operating_cash_flow) },
  { key: "disclosure", header: "Data", render: (r) => r.disclosure_complete ? "Complete" : "Incomplete" },
];

export function SyntheticScreenerPage() {
  const [sector, setSector] = useState("");
  const [maxPe, setMaxPe] = useState("");
  const [minRoe, setMinRoe] = useState("");
  const [minGrowth, setMinGrowth] = useState("");
  const [maxDebt, setMaxDebt] = useState("");
  const [minFcf, setMinFcf] = useState("");
  const [rows, setRows] = useState<SyntheticScreenerRow[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [runKey, setRunKey] = useState(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    screenSyntheticCompanies({
      sector: sector || undefined,
      max_pe: maxPe ? Number(maxPe) : undefined,
      min_roe: minRoe ? Number(minRoe) / 100 : undefined,
      min_revenue_growth: minGrowth ? Number(minGrowth) / 100 : undefined,
      max_debt_equity: maxDebt ? Number(maxDebt) : undefined,
      min_fcf_yield: minFcf ? Number(minFcf) / 100 : undefined,
      limit: 500,
    }).then((result) => {
      if (!active) return;
      if (result.simulated_data !== true || result.data_source !== "SYNTHETIC") {
        setRows([]);
        setError("Data provenance check failed. Results were not displayed.");
        return;
      }
      setRows(result.companies);
      setTotal(result.total);
    }).catch((err: unknown) => {
      if (!active) return;
      setRows([]);
      setError(err instanceof ApiError && err.status === 401
        ? "Please sign in to use the synthetic screener."
        : err instanceof ApiError && err.status === 404
          ? "Synthetic research is disabled in this environment."
          : err instanceof Error ? err.message : "Could not run the synthetic screener.");
    }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [sector, maxPe, minRoe, minGrowth, maxDebt, minFcf, runKey]);

  const field = "w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm";
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Synthetic Stock Screener</h1>
          <p className="mt-1 text-sm text-slate-500">Fundamental filters across 500 fictional Indian companies.</p>
        </div>
        <span className="rounded-full border border-amber-300 bg-amber-50 px-2.5 py-1 text-xs font-bold text-amber-800">SIMULATED DATA</span>
      </div>
      <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
        Development dataset only. No real securities, live quotes, investment recommendations or portfolio actions.
        Valuation ratios use deterministic reference prices and are not current market valuations.
      </div>
      <Card title="Fundamental filters">
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
          <label className="text-xs font-medium text-slate-600">Sector
            <select className={field} value={sector} onChange={(e) => setSector(e.target.value)}>
              <option value="">All sectors</option>{sectors.map((s) => <option key={s}>{s}</option>)}
            </select>
          </label>
          <label className="text-xs font-medium text-slate-600">Maximum P/E
            <input className={field} type="number" min="0.01" max="500" step="1" placeholder="e.g. 30" value={maxPe} onChange={(e) => setMaxPe(e.target.value)} />
          </label>
          <label className="text-xs font-medium text-slate-600">Minimum ROE (%)
            <input className={field} type="number" min="-100" max="500" step="1" placeholder="e.g. 12" value={minRoe} onChange={(e) => setMinRoe(e.target.value)} />
          </label>
          <label className="text-xs font-medium text-slate-600">Revenue growth min (%)
            <input className={field} type="number" min="-100" max="500" step="1" placeholder="e.g. 8" value={minGrowth} onChange={(e) => setMinGrowth(e.target.value)} />
          </label>
          <label className="text-xs font-medium text-slate-600">Maximum debt / equity
            <input className={field} type="number" min="0" max="100" step="0.1" placeholder="e.g. 1.5" value={maxDebt} onChange={(e) => setMaxDebt(e.target.value)} />
          </label>
          <label className="text-xs font-medium text-slate-600">FCF yield min (%)
            <input className={field} type="number" min="-100" max="500" step="1" placeholder="e.g. 3" value={minFcf} onChange={(e) => setMinFcf(e.target.value)} />
          </label>
        </div>
        <div className="mt-4 flex items-center justify-between gap-3">
          <p className="text-xs text-slate-500">Missing or invalid metrics do not pass an active filter.</p>
          <button className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium hover:bg-slate-50" onClick={() => {
            setSector(""); setMaxPe(""); setMinRoe(""); setMinGrowth(""); setMaxDebt(""); setMinFcf(""); setRunKey((v) => v + 1);
          }}>Reset filters</button>
        </div>
      </Card>
      <Card title={loading ? "Screening…" : `Results · ${total} matching companies`}>
        {loading && <div className="flex items-center gap-2 py-6 text-sm text-slate-500"><Spinner /> Calculating synthetic fundamentals…</div>}
        {error && <p role="alert" className="py-4 text-sm text-red-700">{error}</p>}
        {!loading && !error && <Table columns={columns} rows={rows} rowKey={(r) => r.symbol} />}
        {!loading && !error && rows.length === 0 && <p className="py-4 text-sm text-slate-500">No companies match these filters.</p>}
        <p className="mt-3 text-xs text-slate-400">Ratios are decimals internally (shown as percentages where appropriate). Revenue, profit and cash-flow values are synthetic nominal units. Data quality is shown per company.</p>
      </Card>
    </div>
  );
}
