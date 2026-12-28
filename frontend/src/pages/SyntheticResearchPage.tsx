import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ApiError } from "../api/client";
import {
  getSyntheticCompany,
  searchSyntheticCompanies,
  type SyntheticCompany,
  type SyntheticProfile,
  type SyntheticStatement,
} from "../api/syntheticResearch";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { Spinner } from "../components/ui/Spinner";
import { Table, type Column } from "../components/ui/Table";
import { useMarket } from "../market/MarketProvider";

function money(value: number | null | undefined, currency: string): string {
  if (value == null || !Number.isFinite(value)) return "—";
  return new Intl.NumberFormat("en-IN", { style: "currency", currency, maximumFractionDigits: 2 }).format(value);
}
function number(value: number | null | undefined, digits = 2): string {
  return value == null || !Number.isFinite(value) ? "—" : value.toFixed(digits);
}
function pct(value: number | null | undefined): string {
  return value == null || !Number.isFinite(value) ? "—" : `${(value * 100).toFixed(2)}%`;
}

const statementColumns: Column<SyntheticStatement>[] = [
  { key: "year", header: "Year", render: (row) => row.year },
  { key: "revenue", header: "Revenue", render: (row) => money(row.revenue, "INR") },
  { key: "ebitda", header: "EBITDA", render: (row) => money(row.ebitda, "INR") },
  { key: "profit", header: "Net profit", render: (row) => money(row.net_profit, "INR") },
  { key: "eps", header: "EPS", render: (row) => number(row.eps) },
  { key: "ocf", header: "Operating cash flow", render: (row) => money(row.operating_cash_flow, "INR") },
  { key: "fcf", header: "Free cash flow", render: (row) => money(row.free_cash_flow, "INR") },
  { key: "disclosure", header: "Disclosure", render: (row) => row.disclosure_complete ? "Complete" : "Incomplete" },
];

export function SyntheticResearchPage() {
  const market = useMarket();
  const [params, setParams] = useSearchParams();
  const selectedSymbol = params.get("symbol")?.toUpperCase() ?? "";
  const [query, setQuery] = useState("");
  const [companies, setCompanies] = useState<SyntheticCompany[]>([]);
  const [selected, setSelected] = useState<SyntheticProfile | null>(null);
  const [loadingList, setLoadingList] = useState(false);
  const [loadingProfile, setLoadingProfile] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [listError, setListError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoadingList(true);
    setListError(null);
    searchSyntheticCompanies(query.trim(), 40)
      .then((result) => { if (active) setCompanies(result.companies); })
      .catch((err: unknown) => {
        if (!active) return;
        const message = err instanceof ApiError && err.status === 404
          ? "Synthetic research is disabled in this environment."
          : err instanceof ApiError && err.status === 401
            ? "Please sign in to access the synthetic research workspace."
            : err instanceof Error ? err.message : "Could not load synthetic companies.";
        setListError(message);
      })
      .finally(() => { if (active) setLoadingList(false); });
    return () => { active = false; };
  }, [query]);

  useEffect(() => {
    if (!selectedSymbol) {
      setSelected(null);
      setError(null);
      return;
    }
    let active = true;
    setLoadingProfile(true);
    setError(null);
    getSyntheticCompany(selectedSymbol)
      .then((profile) => {
        if (active) {
          if (profile.data_source !== "SYNTHETIC" || profile.simulated_data !== true) {
            setSelected(null);
            setError("Data provenance check failed. This profile was not displayed.");
            return;
          }
          setSelected(profile);
        }
      })
      .catch((err: unknown) => {
        if (!active) return;
        setSelected(null);
        setError(err instanceof Error ? err.message : "Could not load company profile.");
      })
      .finally(() => { if (active) setLoadingProfile(false); });
    return () => { active = false; };
  }, [selectedSymbol]);

  const selectCompany = (symbol: string) => setParams({ symbol });
  const currency = market.currency === "INR" ? "INR" : "INR";
  const profile = selected;
  const prices = profile?.prices.slice(-30).reverse() ?? [];
  const priceColumns = [
    { key: "date", header: "Date", render: (row: (typeof prices)[number]) => row.date },
    { key: "close", header: "Close", render: (row: (typeof prices)[number]) => money(row.close, currency) },
    { key: "adjusted", header: "Adjusted close", render: (row: (typeof prices)[number]) => money(row.adjusted_close, currency) },
    { key: "range", header: "Day range", render: (row: (typeof prices)[number]) => `${number(row.low)} – ${number(row.high)}` },
    { key: "volume", header: "Volume", render: (row: (typeof prices)[number]) => row.volume.toLocaleString("en-IN") },
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Synthetic Research</h1>
            <span className="rounded-full border border-amber-300 bg-amber-50 px-2.5 py-1 text-xs font-bold text-amber-800">SIMULATED DATA</span>
          </div>
          <p className="mt-1 max-w-3xl text-sm text-slate-500">
            Fictional Indian companies for product testing and research workflow validation. No real exchange listings or live prices.
          </p>
        </div>
        <Link to="/market" className="text-sm text-brand-600 hover:underline">← Market overview</Link>
      </div>

      <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
        <strong>Development dataset only.</strong> NXQ tickers are fictional identifiers. These figures are deterministic simulations,
        not investment research, recommendations, or executable market data. Your actual portfolio is not modified.
      </div>

      <div className="grid gap-5 lg:grid-cols-[minmax(260px,0.85fr)_minmax(0,2fr)]">
        <Card title="Fictional company universe">
          <label htmlFor="synthetic-search" className="mb-1 block text-xs font-medium text-slate-500">Search name, ticker, sector or industry</label>
          <input
            id="synthetic-search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Try NXQ001 or Banking"
            className="mb-3 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-brand-500"
          />
          {loadingList && <div className="flex items-center gap-2 py-3 text-sm text-slate-500"><Spinner /> Loading companies…</div>}
          {listError && <p role="alert" className="py-3 text-sm text-red-700">{listError}</p>}
          {!loadingList && !listError && (
            <div className="max-h-[620px] space-y-1 overflow-y-auto">
              {companies.map((company) => (
                <button
                  key={company.id}
                  type="button"
                  onClick={() => selectCompany(company.symbol)}
                  className={`w-full rounded-lg border px-3 py-2 text-left transition-colors ${selectedSymbol === company.symbol ? "border-brand-400 bg-brand-50" : "border-transparent hover:border-slate-200 hover:bg-slate-50"}`}
                >
                  <span className="flex items-center justify-between gap-2">
                    <span className="text-sm font-semibold text-slate-800">{company.name}</span>
                    <span className="font-mono text-xs text-brand-700">{company.symbol}</span>
                  </span>
                  <span className="mt-1 block text-xs text-slate-500">{company.sector} · {company.market_cap_class} cap</span>
                </button>
              ))}
              {companies.length === 0 && <p className="py-4 text-sm text-slate-400">No matching fictional companies.</p>}
            </div>
          )}
        </Card>

        <div className="min-w-0 space-y-4">
          {loadingProfile && <Card><div className="flex items-center gap-2 text-sm text-slate-500"><Spinner /> Loading synthetic profile…</div></Card>}
          {error && <Card><p role="alert" className="text-sm text-red-700">{error}</p></Card>}
          {!selectedSymbol && !loadingProfile && (
            <Card title="Select a company">
              <p className="text-sm text-slate-500">Choose a fictional company to inspect its five-year price history, financial statements, ratios and corporate actions.</p>
            </Card>
          )}
          {profile && (
            <>
              <Card>
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <h2 className="text-xl font-semibold text-slate-900">{profile.company.name}</h2>
                      <span className="rounded bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-800">SIMULATED</span>
                    </div>
                    <p className="mt-1 text-sm text-slate-500">{profile.company.symbol} · {profile.company.sector} / {profile.company.industry}</p>
                    <p className="mt-1 text-xs text-slate-400">Scenario: {profile.company.scenario.replaceAll("_", " ")} · Status: {profile.company.trading_status}</p>
                  </div>
                  <div className="text-right">
                    <p className="text-xs text-slate-500">Latest generated close</p>
                    <p className="text-2xl font-semibold text-slate-900">{profile.latest_price ? money(profile.latest_price.close, currency) : "—"}</p>
                    <p className="text-xs text-slate-400">{profile.latest_price?.date ?? "No price history"}</p>
                  </div>
                </div>
              </Card>

              <Card title="Derived financial ratios">
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-4">
                  {Object.entries(profile.ratios).map(([key, value]) => (
                    <div key={key} className="rounded-lg bg-slate-50 p-3">
                      <p className="text-xs capitalize text-slate-500">{key.replaceAll("_", " ")}</p>
                      <p className="mt-1 text-lg font-semibold text-slate-900">{key.includes("margin") || key.includes("yield") || key === "roe" ? pct(value) : number(value)}</p>
                    </div>
                  ))}
                </div>
                <p className="mt-3 text-xs text-slate-400">Ratios are derived from the generated financial statements and latest generated close. Undefined or invalid denominators are shown as unavailable.</p>
              </Card>

              <Card title="Annual financial statements (₹ nominal simulation units)">
                <Table columns={statementColumns} rows={[...profile.financials.annual].reverse()} rowKey={(row) => row.year} />
              </Card>

              <Card title="Quarterly financial statements">
                <Table
                  columns={[
                    { key: "period", header: "Period", render: (row) => `Q${row.quarter} ${row.year}` },
                    { key: "revenue", header: "Revenue", render: (row) => money(row.revenue, currency) },
                    { key: "ebitda", header: "EBITDA", render: (row) => money(row.ebitda, currency) },
                    { key: "profit", header: "Net profit", render: (row) => money(row.net_profit, currency) },
                    { key: "ocf", header: "Operating CF", render: (row) => money(row.operating_cash_flow, currency) },
                    { key: "disclosure", header: "Disclosure", render: (row) => row.disclosure_complete ? "Complete" : "Incomplete" },
                  ]}
                  rows={profile.financials.quarterly.slice(-12).reverse()}
                  rowKey={(row) => `${row.year}-Q${row.quarter}`}
                />
              </Card>

              <Card title="Historical prices — latest 30 sessions">
                <Table columns={priceColumns} rows={prices} rowKey={(row) => row.date} />
                <p className="mt-2 text-xs text-slate-400">Adjusted close is provided separately from unadjusted OHLC. All prices and volumes are synthetic.</p>
              </Card>

              <Card title="Corporate actions">
                {profile.corporate_actions.length === 0 ? <p className="text-sm text-slate-400">No generated corporate actions for this company.</p> : (
                  <Table
                    columns={[
                      { key: "date", header: "Effective date", render: (row) => row.effective_date },
                      { key: "type", header: "Action", render: (row) => row.action_type.replaceAll("_", " ") },
                      { key: "cash", header: "Cash amount", render: (row) => row.cash_amount == null ? "—" : money(row.cash_amount, currency) },
                      { key: "ratio", header: "Ratio", render: (row) => row.split_ratio == null ? "—" : `${row.split_ratio}:1` },
                      { key: "symbol", header: "New symbol", render: (row) => row.new_symbol ?? "—" },
                    ]}
                    rows={profile.corporate_actions}
                    rowKey={(row) => `${row.effective_date}-${row.action_type}`}
                  />
                )}
              </Card>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
