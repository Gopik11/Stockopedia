import { useEffect, useState } from "react";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { Table } from "../components/ui/Table";
import { GroupAttributionChart } from "../components/attribution/GroupAttributionChart";
import { ForecastLineChart } from "../components/predictive/ForecastLineChart";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { useFactorForecast } from "../hooks/usePredictive";
import { useAccounts } from "../hooks/usePortfolio";
import { usePortfolioData } from "../hooks/usePortfolioData";
import type { BetaDriftResult } from "../api/types";

function parseReturnsBySymbol(input: string): Record<string, number[]> {
  const returns: Record<string, number[]> = {};
  for (const line of input.split("\n")) {
    const [symbol, values] = line.split(":");
    if (!symbol || !values) continue;
    returns[symbol.trim()] = values
      .split(",")
      .map((v) => Number(v.trim()))
      .filter((v) => !Number.isNaN(v));
  }
  return returns;
}

export function FactorForecastPage() {
  const [instrumentInput, setInstrumentInput] = useState(
    "AAPL: 0.01, 0.02, -0.01, 0.03, 0.00, 0.015, -0.02, 0.01, 0.02, -0.01, 0.03, 0.00, 0.015, -0.02, 0.01, 0.02, -0.01, 0.03, 0.00, 0.015, -0.02, 0.01, 0.03, 0.01",
  );
  const [factorInput, setFactorInput] = useState(
    "market: 0.005, 0.015, -0.02, 0.02, 0.01, 0.01, -0.015, 0.02, 0.015, -0.02, 0.02, 0.01, 0.01, -0.015, 0.02, 0.015, -0.02, 0.02, 0.01, 0.01, -0.015, 0.02, 0.02, 0.01",
  );

  const { data, loading, error, compute } = useFactorForecast();
  const [selectedRow, setSelectedRow] = useState<BetaDriftResult | null>(null);

  const { accounts } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const resolvedAccountId = accountId ?? accounts[0]?.id ?? null;
  useEffect(() => {
    if (accountId === null && accounts.length > 0) setAccountId(accounts[0].id);
  }, [accounts, accountId]);
  const [mode, setMode] = useState<"holdings" | "paste">("holdings");
  const { portfolioData, loading: portfolioLoading } = usePortfolioData(resolvedAccountId);

  const canRunFromHoldings = mode === "holdings" && (portfolioData?.symbols.length ?? 0) > 0;

  function handleAccountChange(id: number | null) {
    setAccountId(id);
    setMode(id === null ? "paste" : "holdings");
  }

  async function handleCompute() {
    const result =
      mode === "holdings" && portfolioData
        ? await compute({
            instrument_returns: portfolioData.returns_by_symbol,
            factor_returns: portfolioData.factor_returns,
          })
        : await compute({
            instrument_returns: parseReturnsBySymbol(instrumentInput),
            factor_returns: parseReturnsBySymbol(factorInput),
          });
    setSelectedRow(result.beta_drift[0] ?? null);
  }

  const pcaVarianceByComponent = Object.fromEntries(
    (data?.pca.components ?? []).map((component, i) => [component, data?.pca.explained_variance_ratio[i] ?? 0]),
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">Factor Forecast</h1>
        <AccountSelector accounts={accounts} selectedId={resolvedAccountId} onChange={handleAccountChange} />
      </div>

      <Card title="Inputs">
        <div className="mb-3 flex gap-2">
          <button
            type="button"
            onClick={() => setMode("holdings")}
            className={`rounded-lg border px-3 py-1.5 text-sm font-medium ${
              mode === "holdings" ? "border-brand-600 bg-brand-50 text-brand-700" : "border-slate-300 text-slate-600"
            }`}
          >
            My Holdings
          </button>
          <button
            type="button"
            onClick={() => setMode("paste")}
            className={`rounded-lg border px-3 py-1.5 text-sm font-medium ${
              mode === "paste" ? "border-brand-600 bg-brand-50 text-brand-700" : "border-slate-300 text-slate-600"
            }`}
          >
            Paste Data
          </button>
        </div>

        {mode === "holdings" ? (
          <div>
            {resolvedAccountId === null ? (
              <p className="text-sm text-slate-400">Select an account above to forecast factor drift from its real held positions.</p>
            ) : portfolioLoading ? (
              <p className="text-sm text-slate-400">Loading real price history…</p>
            ) : (portfolioData?.symbols.length ?? 0) === 0 ? (
              <p className="text-sm text-slate-400">
                No held symbol has at least {portfolioData?.min_history_length ?? 35} days of real ingested price
                history yet. Switch to "Paste Data", or ingest more history from the Data Validation page.
              </p>
            ) : (
              <p className="text-sm text-slate-600">
                Using real returns for {portfolioData!.symbols.length} held symbol
                {portfolioData!.symbols.length === 1 ? "" : "s"}: {portfolioData!.symbols.join(", ")}. The "market"
                factor is an equal-weighted average return across them (this platform has no real index feed — see
                the backend README).
              </p>
            )}
          </div>
        ) : (
          <>
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
              Instrument Returns (SYMBOL: r1, r2, ...)
            </label>
            <textarea
              className="mb-3 w-full rounded-lg border border-slate-300 p-3 font-mono text-xs"
              rows={3}
              value={instrumentInput}
              onChange={(e) => setInstrumentInput(e.target.value)}
            />
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
              Factor Returns (FACTOR: r1, r2, ...)
            </label>
            <textarea
              className="w-full rounded-lg border border-slate-300 p-3 font-mono text-xs"
              rows={3}
              value={factorInput}
              onChange={(e) => setFactorInput(e.target.value)}
            />
          </>
        )}
        <div className="mt-3">
          <Button onClick={handleCompute} disabled={loading || (mode === "holdings" && !canRunFromHoldings)}>
            {loading ? "Forecasting…" : "Forecast Factor Drift"}
          </Button>
        </div>
        {error && <ErrorBanner message={error.message} />}
      </Card>

      <Card title="Beta Drift Warnings">
        <Table
          rows={data?.beta_drift ?? []}
          rowKey={(row) => `${row.symbol}-${row.factor}`}
          emptyMessage="Run a forecast to see beta drift."
          columns={[
            { key: "symbol", header: "Symbol", render: (r) => r.symbol },
            { key: "factor", header: "Factor", render: (r) => r.factor },
            { key: "beta", header: "Current Beta", render: (r) => r.current_beta.toFixed(3) },
            { key: "slope", header: "Slope/Period", render: (r) => r.slope_per_period.toFixed(4) },
            { key: "score", header: "Drift Score", render: (r) => r.drift_score.toFixed(2) },
            {
              key: "warning",
              header: "Warning",
              render: (r) => (r.drift_warning ? <span className="text-red-600">Yes</span> : "No"),
            },
            {
              key: "view",
              header: "",
              render: (r) => (
                <button
                  type="button"
                  onClick={() => setSelectedRow(r)}
                  className="text-brand-600 underline hover:text-brand-700"
                >
                  View forecast
                </button>
              ),
            },
          ]}
        />
      </Card>

      <Card title={selectedRow ? `Beta Sensitivity Forecast: ${selectedRow.symbol} / ${selectedRow.factor}` : "Beta Sensitivity Forecast"}>
        <ForecastLineChart
          series={selectedRow ? [selectedRow.current_beta] : []}
          forecastSeries={selectedRow?.forecast ?? []}
          color="#9333ea"
        />
      </Card>

      <Card title="PCA Explained Variance by Component">
        <GroupAttributionChart data={pcaVarianceByComponent} />
      </Card>
    </div>
  );
}
