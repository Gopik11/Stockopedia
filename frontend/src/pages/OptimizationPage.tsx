// The official Mini-nav optimization page — real returns, real holdings, no
// pasted data. It intentionally shows less than the Lab-only
// PortfolioOptimizationPage.tsx (no rebalance trade list, no alpha table, no
// AI analyst commentary): those stay as that page's deeper-tool differentiation.
import { useState } from "react";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { StatTile } from "../components/ui/StatTile";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { GroupAttributionChart } from "../components/attribution/GroupAttributionChart";
import { useAccounts } from "../hooks/usePortfolio";
import { usePortfolioOptimization } from "../hooks/usePortfolioOptimization";
import type { OptimizationMethod } from "../api/types";

const METHOD_LABELS: Record<OptimizationMethod, string> = {
  mean_variance: "Mean-Variance",
  risk_parity: "Risk Parity",
  factor_aware: "Factor-Aware",
  regime_aware: "Regime-Aware",
  ml_enhanced: "ML-Enhanced",
};

function formatPercent(value: number | null | undefined): string {
  return value !== null && value !== undefined ? `${(value * 100).toFixed(2)}%` : "—";
}

export function OptimizationPage() {
  const { accounts } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const [method, setMethod] = useState<OptimizationMethod>("mean_variance");
  const [maxWeight, setMaxWeight] = useState("0.4");
  const { latest, loading, runningOptimization, error, runOptimization } = usePortfolioOptimization(accountId);

  async function handleOptimize() {
    const parsedMaxWeight = Number(maxWeight);
    await runOptimization(method, {
      max_weight: Number.isFinite(parsedMaxWeight) && parsedMaxWeight > 0 ? parsedMaxWeight : undefined,
    });
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">Optimization</h1>
        <AccountSelector accounts={accounts} selectedId={accountId} onChange={setAccountId} />
      </div>

      <Card title="Run">
        <div className="flex flex-wrap items-end gap-3">
          <label className="text-sm text-slate-600">
            Method
            <select
              className="mt-1 block rounded-lg border border-slate-300 px-3 py-2 text-sm"
              value={method}
              onChange={(event) => setMethod(event.target.value as OptimizationMethod)}
            >
              {Object.entries(METHOD_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <label className="text-sm text-slate-600">
            Max position weight
            <input
              type="number"
              min={0}
              max={1}
              step={0.05}
              className="mt-1 block w-32 rounded-lg border border-slate-300 px-3 py-2 text-sm"
              value={maxWeight}
              onChange={(event) => setMaxWeight(event.target.value)}
            />
          </label>
          <Button onClick={handleOptimize} disabled={!accountId || runningOptimization}>
            {runningOptimization ? "Optimizing…" : "Run Optimizer"}
          </Button>
        </div>
        {error && <ErrorBanner message={error.message} />}
        {!accountId && <p className="mt-2 text-sm text-slate-400">Select an account to optimize its real holdings.</p>}
        {!loading && accountId && !latest && (
          <p className="mt-2 text-sm text-slate-400">
            No optimization has been run yet. This uses your account's real, ingested price history — not pasted data.
          </p>
        )}
      </Card>

      {latest && Object.keys(latest.optimal_weights).length > 0 && (
        <>
          <Card title="Allocation">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <p className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-500">Current Weights</p>
                <GroupAttributionChart data={latest.current_weights} />
              </div>
              <div>
                <p className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-500">
                  Optimal Weights ({METHOD_LABELS[latest.method]})
                </p>
                <GroupAttributionChart data={latest.optimal_weights} />
              </div>
            </div>
            {latest.symbols_excluded.length > 0 && (
              <p className="mt-3 text-xs text-slate-500">
                Excluded (insufficient price history): {latest.symbols_excluded.join(", ")}.
              </p>
            )}
          </Card>

          <Card title="Risk Metrics">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <StatTile label="Expected Return" value={formatPercent(latest.risk_metrics.expected_return)} />
              <StatTile label="Expected Volatility" value={formatPercent(latest.risk_metrics.expected_volatility)} />
              <StatTile label="Expected Drawdown" value={formatPercent(latest.risk_metrics.expected_drawdown)} />
              <StatTile
                label="Sharpe Ratio"
                value={latest.risk_metrics.sharpe_ratio !== null ? latest.risk_metrics.sharpe_ratio.toFixed(2) : "—"}
              />
            </div>
          </Card>
        </>
      )}

      {latest && Object.keys(latest.optimal_weights).length === 0 && (
        <ErrorBanner message={latest.notes[0] ?? "The last optimization run had nothing to allocate."} />
      )}
    </div>
  );
}
