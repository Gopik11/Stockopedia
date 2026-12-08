import { useEffect, useState } from "react";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { StatTile } from "../components/ui/StatTile";
import { GroupAttributionChart } from "../components/attribution/GroupAttributionChart";
import { CorrelationMatrix } from "../components/analytics/CorrelationMatrix";
import { VolatilitySummary } from "../components/predictive/VolatilitySummary";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { usePortfolioRiskForecast } from "../hooks/usePredictive";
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

export function PredictivePortfolioRiskPage() {
  const [returnsInput, setReturnsInput] = useState(
    "AAPL: 0.01, 0.02, -0.01, 0.03, 0.00, 0.015, -0.02, 0.01, 0.02, -0.01, 0.03\nMSFT: 0.02, 0.01, -0.02, 0.04, 0.01, 0.02, -0.015, 0.02, 0.01, -0.02, 0.04",
  );
  const [weightsInput, setWeightsInput] = useState("AAPL: 0.6\nMSFT: 0.4");

  const { data, loading, error, compute } = usePortfolioRiskForecast();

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
    const returnsBySymbol =
      mode === "holdings" && portfolioData ? portfolioData.returns_by_symbol : parseReturnsBySymbol(returnsInput);
    const weights = mode === "holdings" && portfolioData ? portfolioData.weights : parseWeights(weightsInput);
    await compute({ returns_by_symbol: returnsBySymbol, weights });
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">Predictive Portfolio Risk</h1>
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
              <p className="text-sm text-slate-400">Select an account above to forecast risk from its real held positions.</p>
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
              className="w-full rounded-lg border border-slate-300 p-3 font-mono text-xs"
              rows={2}
              value={weightsInput}
              onChange={(e) => setWeightsInput(e.target.value)}
            />
          </>
        )}
        <div className="mt-3">
          <Button onClick={handleCompute} disabled={loading || (mode === "holdings" && !canRunFromHoldings)}>
            {loading ? "Simulating…" : "Forecast Portfolio Risk"}
          </Button>
        </div>
        {error && <ErrorBanner message={error.message} />}
      </Card>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <StatTile
          label="Forward Portfolio Volatility"
          value={data ? `${(data.forward_portfolio_volatility * 100).toFixed(1)}%` : "—"}
        />
        <StatTile label="Expected Drawdown" value={data ? `${(data.expected_drawdown * 100).toFixed(1)}%` : "—"} />
        <StatTile
          label="Worst Case (95th pct)"
          value={data ? `${(data.worst_case_drawdown_95pct * 100).toFixed(1)}%` : "—"}
        />
      </div>

      <Card title="Forward Volatility per Asset">
        <GroupAttributionChart data={data?.forward_volatility ?? {}} />
        {data && <VolatilitySummary annualizedVolatility={data.forward_portfolio_volatility} />}
      </Card>

      <Card title="Expected Correlation Structure">
        <CorrelationMatrix result={data ? { symbols: data.symbols, matrix: data.expected_correlation } : null} />
      </Card>
    </div>
  );
}
