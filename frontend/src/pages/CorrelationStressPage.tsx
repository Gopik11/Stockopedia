import { useEffect, useState } from "react";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { StatTile } from "../components/ui/StatTile";
import { Table } from "../components/ui/Table";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { useStressForecast } from "../hooks/usePredictive";
import { useAccounts } from "../hooks/usePortfolio";
import { usePortfolioData } from "../hooks/usePortfolioData";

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

function parseWeights(input: string): Record<string, number> {
  const weights: Record<string, number> = {};
  for (const line of input.split("\n")) {
    const [symbol, value] = line.split(":");
    if (!symbol || value === undefined) continue;
    const parsed = Number(value.trim());
    if (!Number.isNaN(parsed)) weights[symbol.trim()] = parsed;
  }
  return weights;
}

export function CorrelationStressPage() {
  const [returnsInput, setReturnsInput] = useState(
    "AAPL: 0.01, 0.02, -0.01, 0.03, 0.00, 0.015, -0.02, 0.01, 0.02, -0.01, 0.03, 0.00, 0.015, -0.02, 0.01, 0.02, -0.01, 0.03, 0.00, 0.015, -0.02\nMSFT: 0.02, 0.01, -0.02, 0.04, 0.01, 0.02, -0.015, 0.02, 0.01, -0.02, 0.04, 0.01, 0.02, -0.015, 0.02, 0.01, -0.02, 0.04, 0.01, 0.02, -0.015",
  );
  const [weightsInput, setWeightsInput] = useState("AAPL: 0.5\nMSFT: 0.5");
  const [shockSymbol, setShockSymbol] = useState("AAPL");
  const [shockPct, setShockPct] = useState(-0.10);

  const { data, loading, error, compute } = useStressForecast();

  const { accounts } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const [mode, setMode] = useState<"holdings" | "paste">("paste");
  const { portfolioData, loading: portfolioLoading } = usePortfolioData(accountId);

  const canRunFromHoldings = mode === "holdings" && (portfolioData?.symbols.length ?? 0) > 0;

  useEffect(() => {
    if (mode === "holdings" && portfolioData && portfolioData.symbols.length > 0) {
      setShockSymbol(portfolioData.symbols[0]);
    }
  }, [mode, portfolioData]);

  function handleAccountChange(id: number | null) {
    setAccountId(id);
    setMode(id === null ? "paste" : "holdings");
  }

  async function handleCompute() {
    const returnsBySymbol =
      mode === "holdings" && portfolioData ? portfolioData.returns_by_symbol : parseReturnsBySymbol(returnsInput);
    const weights = mode === "holdings" && portfolioData ? portfolioData.weights : parseWeights(weightsInput);
    await compute({
      returns_by_symbol: returnsBySymbol,
      weights,
      shock_symbol: shockSymbol,
      shock_pct: shockPct,
    });
  }

  const impactRows = Object.entries(data?.stress_propagation.position_impacts ?? {}).map(([symbol, impact]) => ({
    symbol,
    impact,
  }));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">Correlation &amp; Stress</h1>
        <AccountSelector accounts={accounts} selectedId={accountId} onChange={handleAccountChange} />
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
          <div className="mb-3">
            {accountId === null ? (
              <p className="text-sm text-slate-400">Select an account above to stress-test its real held positions.</p>
            ) : portfolioLoading ? (
              <p className="text-sm text-slate-400">Loading real price history…</p>
            ) : (portfolioData?.symbols.length ?? 0) === 0 ? (
              <p className="text-sm text-slate-400">
                No held symbol has at least {portfolioData?.min_history_length ?? 35} days of real ingested price
                history yet. Switch to "Paste Data", or ingest more history from the Data Validation page.
              </p>
            ) : (
              <p className="text-sm text-slate-600">
                Using real returns and cost-basis weights for {portfolioData!.symbols.length} held symbol
                {portfolioData!.symbols.length === 1 ? "" : "s"}: {portfolioData!.symbols.join(", ")}.
              </p>
            )}
          </div>
        ) : (
          <>
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
              Returns by Symbol (SYMBOL: r1, r2, ...)
            </label>
            <textarea
              className="mb-3 w-full rounded-lg border border-slate-300 p-3 font-mono text-xs"
              rows={3}
              value={returnsInput}
              onChange={(e) => setReturnsInput(e.target.value)}
            />
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
              Weights (SYMBOL: w)
            </label>
            <textarea
              className="mb-3 w-full rounded-lg border border-slate-300 p-3 font-mono text-xs"
              rows={2}
              value={weightsInput}
              onChange={(e) => setWeightsInput(e.target.value)}
            />
          </>
        )}
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
              Shock Symbol
            </label>
            {mode === "holdings" && (portfolioData?.symbols.length ?? 0) > 0 ? (
              <select
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                value={shockSymbol}
                onChange={(e) => setShockSymbol(e.target.value)}
              >
                {portfolioData!.symbols.map((symbol) => (
                  <option key={symbol} value={symbol}>
                    {symbol}
                  </option>
                ))}
              </select>
            ) : (
              <input
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
                value={shockSymbol}
                onChange={(e) => setShockSymbol(e.target.value.toUpperCase())}
              />
            )}
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
              Shock % (e.g. -0.10 for -10%)
            </label>
            <input
              type="number"
              step="0.01"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              value={shockPct}
              onChange={(e) => setShockPct(Number(e.target.value))}
            />
          </div>
        </div>
        <div className="mt-3">
          <Button onClick={handleCompute} disabled={loading || (mode === "holdings" && !canRunFromHoldings)}>
            {loading ? "Simulating…" : "Run Stress Simulation"}
          </Button>
        </div>
        {error && <ErrorBanner message={error.message} />}
      </Card>

      <StatTile
        label="Portfolio Impact"
        value={data ? `${(data.stress_propagation.portfolio_impact_pct * 100).toFixed(2)}%` : "—"}
        hint={data ? `If ${data.stress_propagation.shock_symbol} moves ${(data.stress_propagation.shock_pct * 100).toFixed(0)}%` : undefined}
      />

      <Card title="Position Impacts">
        <Table
          rows={impactRows}
          rowKey={(row) => row.symbol}
          emptyMessage="Run a simulation to see position-level impact."
          columns={[
            { key: "symbol", header: "Symbol", render: (r) => r.symbol },
            { key: "impact", header: "Implied Impact", render: (r) => `${(r.impact * 100).toFixed(2)}%` },
          ]}
        />
      </Card>

      <Card title="Correlation Spike Warnings">
        <Table
          rows={data?.correlation_forecasts ?? []}
          rowKey={(row) => `${row.symbol_a}-${row.symbol_b}`}
          emptyMessage="Run a simulation to see correlation spike forecasts."
          columns={[
            { key: "pair", header: "Pair", render: (r) => `${r.symbol_a} / ${r.symbol_b}` },
            { key: "current", header: "Current Corr.", render: (r) => r.current_correlation.toFixed(2) },
            { key: "slope", header: "Slope/Period", render: (r) => r.slope_per_period.toFixed(4) },
            {
              key: "spike",
              header: "Will Spike?",
              render: (r) => (r.will_spike ? <span className="text-red-600">Yes</span> : "No"),
            },
            {
              key: "periods",
              header: "Periods to Spike",
              render: (r) => (r.periods_to_spike !== null ? r.periods_to_spike : "—"),
            },
          ]}
        />
      </Card>
    </div>
  );
}
