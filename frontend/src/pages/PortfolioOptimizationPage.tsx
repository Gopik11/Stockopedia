// Named `PortfolioOptimizationPage`, not `OptimizationPage` — that name is
// already Phase 2's stateless `/analytics/optimize` page (see OptimizationPage.tsx).
import { useState } from "react";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { StatTile } from "../components/ui/StatTile";
import { Table } from "../components/ui/Table";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { GroupAttributionChart } from "../components/attribution/GroupAttributionChart";
import { useAccounts } from "../hooks/usePortfolio";
import { usePortfolioOptimization } from "../hooks/usePortfolioOptimization";
import type { OptimizationMethod } from "../api/types";
import { getActiveMarket } from "../market/format";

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

function formatSignedPercent(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  const sign = value >= 0 ? "+" : "";
  return `${sign}${(value * 100).toFixed(2)}%`;
}

export function PortfolioOptimizationPage() {
  const { accounts } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const [method, setMethod] = useState<OptimizationMethod>("mean_variance");
  const { latest, analysis, loading, runningOptimization, error, runOptimization } =
    usePortfolioOptimization(accountId);

  const alphaRows = latest
    ? Object.keys(latest.optimal_weights).map((asset) => ({
        asset,
        alpha: latest.alpha_scores[asset] ?? null,
        weight: latest.optimal_weights[asset],
      }))
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">Portfolio Optimization &amp; Allocation</h1>
        <div className="flex items-center gap-3">
          <AccountSelector accounts={accounts} selectedId={accountId} onChange={setAccountId} />
          <select
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            value={method}
            onChange={(event) => setMethod(event.target.value as OptimizationMethod)}
          >
            {Object.entries(METHOD_LABELS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
          <Button onClick={() => runOptimization(method)} disabled={!accountId || runningOptimization}>
            {runningOptimization ? "Optimizing…" : "Run Optimization"}
          </Button>
        </div>
      </div>

      {error && <ErrorBanner message={error.message} />}
      {!loading && accountId && !latest && (
        <ErrorBanner message='No optimization has been run yet. Click "Run Optimization" — a meaningful result needs open positions with ingested price history (see the backend README).' />
      )}
      {latest && Object.keys(latest.optimal_weights).length === 0 && (
        <ErrorBanner message={latest.notes[0] ?? "The last optimization run had nothing to allocate."} />
      )}

      <Card title="Optimal Allocation">
        {latest && Object.keys(latest.optimal_weights).length > 0 ? (
          <div className="space-y-4">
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
              <p className="text-xs text-slate-500">
                Excluded from this optimization: {latest.symbols_excluded.join(", ")}.
              </p>
            )}
          </div>
        ) : (
          <p className="text-sm text-slate-400">No allocation data yet.</p>
        )}
      </Card>

      <Card title="Risk Metrics">
        {latest ? (
          <div className="space-y-3">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <StatTile label="Expected Return" value={formatPercent(latest.risk_metrics.expected_return)} />
              <StatTile label="Expected Volatility" value={formatPercent(latest.risk_metrics.expected_volatility)} />
              <StatTile label="Expected Drawdown" value={formatPercent(latest.risk_metrics.expected_drawdown)} />
              <StatTile
                label="Sharpe Ratio"
                value={latest.risk_metrics.sharpe_ratio !== null ? latest.risk_metrics.sharpe_ratio.toFixed(2) : "—"}
              />
            </div>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <StatTile
                label="Factor Exposure (Market Beta)"
                value={latest.factor_exposures.market !== undefined ? latest.factor_exposures.market.toFixed(2) : "—"}
              />
              <StatTile
                label="Regime Context"
                value={latest.regime_context ?? "—"}
                hint={latest.regime_adjustment ?? undefined}
              />
            </div>
            {latest.risk_metrics.risk_target !== null && (
              <p className="text-xs text-slate-500">
                Risk target {formatPercent(latest.risk_metrics.risk_target)}:{" "}
                {latest.risk_metrics.risk_target_met
                  ? "met."
                  : "could not be met without relaxing other constraints."}
              </p>
            )}
          </div>
        ) : (
          <p className="text-sm text-slate-400">No risk metrics yet.</p>
        )}
      </Card>

      <Card title="Alpha-Informed Allocation">
        <Table
          rows={alphaRows}
          rowKey={(row) => row.asset}
          emptyMessage="No alpha-informed allocation data yet."
          columns={[
            { key: "asset", header: "Asset", render: (row) => row.asset },
            { key: "alpha", header: "Alpha Score", render: (row) => (row.alpha !== null ? row.alpha.toFixed(3) : "—") },
            { key: "weight", header: "Optimal Weight", render: (row) => formatPercent(row.weight) },
          ]}
        />
      </Card>

      <Card title="Rebalancing">
        {latest ? (
          <div className="space-y-4">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <StatTile label="Turnover" value={formatPercent(latest.rebalance.turnover)} />
              <StatTile
                label="Estimated Cost"
                value={`$${latest.rebalance.estimated_cost.toFixed(2)} (${latest.rebalance.cost_bps_assumption} bps assumption)`}
              />
            </div>
            <Table
              rows={latest.rebalance.trades}
              rowKey={(row) => row.asset}
              emptyMessage="No trades required — the portfolio is already at its target allocation."
              columns={[
                { key: "asset", header: "Asset", render: (row) => row.asset },
                { key: "action", header: "Action", render: (row) => row.action },
                { key: "current_weight", header: "Current", render: (row) => formatPercent(row.current_weight) },
                { key: "target_weight", header: "Target", render: (row) => formatPercent(row.target_weight) },
                { key: "delta_weight", header: "Change", render: (row) => formatSignedPercent(row.delta_weight) },
                { key: "trade_value", header: "Trade Value", render: (row) => `$${row.trade_value.toFixed(2)}` },
              ]}
            />
          </div>
        ) : (
          <p className="text-sm text-slate-400">No rebalancing plan yet.</p>
        )}
      </Card>

      {getActiveMarket().features.research && (
        <Card title="AI Allocation Analyst">
          {analysis && analysis.date ? (
            <div className="space-y-3 text-sm text-slate-700">
              <p>{analysis.allocation_rationale}</p>
              <p className="text-xs text-slate-500">{analysis.risk_commentary}</p>
              <p className="text-xs text-slate-500">{analysis.factor_commentary}</p>
              <p className="text-xs text-slate-500">{analysis.regime_alignment}</p>
              <div>
                <p className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-500">
                  Top Recommended Adjustments
                </p>
                <ul className="list-disc space-y-1 pl-5">
                  {analysis.top_recommended_adjustments.map((item, i) => (
                    <li key={i}>{item}</li>
                  ))}
                </ul>
              </div>
            </div>
          ) : (
            <p className="text-sm text-slate-400">No AI allocation analysis yet.</p>
          )}
        </Card>
      )}
    </div>
  );
}
