import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { StatTile } from "../components/ui/StatTile";
import { Table } from "../components/ui/Table";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { RegimeBadge } from "../components/predictive/RegimeBadge";
import { ForecastLineChart } from "../components/predictive/ForecastLineChart";
import { VolatilitySummary } from "../components/predictive/VolatilitySummary";
import { MLSignalGauge } from "../components/predictive/MLSignalGauge";
import { GroupAttributionChart } from "../components/attribution/GroupAttributionChart";
import { useAccounts } from "../hooks/usePortfolio";
import { useDailyIntelligence } from "../hooks/useDailyIntelligence";

export function DailyIntelligencePage() {
  const { accounts } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const { signals, history, summary, loading, runningPipeline, error, connected, runNow } =
    useDailyIntelligence(accountId);
  const [selectedAsset, setSelectedAsset] = useState<string | null>(null);

  const activeAsset = selectedAsset ?? signals[0]?.asset ?? null;
  const activeSignal = signals.find((s) => s.asset === activeAsset) ?? null;

  const assetHistory = useMemo(
    () =>
      history
        .filter((s) => s.asset === activeAsset)
        .slice()
        .reverse(),
    [history, activeAsset],
  );

  const regimeHistorySeries = assetHistory.map((s) => s.trend_direction ?? 0);
  const volatilityHistorySeries = assetHistory.map((s) => s.forward_volatility ?? 0);
  const volatilityHistoryDates = assetHistory.map((s) => s.date);

  function formatVolPct(value: number): string {
    return `${(value * 100).toFixed(2)}%`;
  }

  const factorDriftEntries = activeSignal?.factor_drift
    ? Object.fromEntries(
        Object.entries(activeSignal.factor_drift).map(([factor, value]) => [factor, value.drift_score]),
      )
    : {};

  const forwardVolatilityByAsset = Object.fromEntries(signals.map((s) => [s.asset, s.forward_volatility ?? 0]));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">Daily Intelligence</h1>
        <div className="flex items-center gap-3">
          <span className={`text-xs font-medium ${connected ? "text-green-600" : "text-red-600"}`}>
            {connected ? "● Live" : "○ Disconnected"}
          </span>
          <AccountSelector accounts={accounts} selectedId={accountId} onChange={setAccountId} />
          <Button onClick={runNow} disabled={!accountId || runningPipeline}>
            {runningPipeline ? "Running…" : "Run Pipeline Now"}
          </Button>
        </div>
      </div>

      {error && <ErrorBanner message={error.message} />}
      {!loading && accountId && signals.length === 0 && (
        <ErrorBanner message='No signals yet for this portfolio. Click "Run Pipeline Now" — the mock market stream needs about 35 seconds of backend uptime first to build enough price history.' />
      )}

      {signals.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {signals.map((s) => (
            <button
              key={s.asset}
              type="button"
              onClick={() => setSelectedAsset(s.asset)}
              className={`rounded-full border px-3 py-1 text-xs font-medium ${
                s.asset === activeAsset
                  ? "border-brand-600 bg-brand-50 text-brand-700"
                  : "border-slate-300 text-slate-600"
              }`}
            >
              {s.asset}
            </button>
          ))}
        </div>
      )}

      <Card title="Today's Regime">
        {activeSignal ? (
          <div className="space-y-3">
            <RegimeBadge label={activeSignal.regime ?? "unknown"} />
            <StatTile label="Trend Direction (Kalman)" value={activeSignal.trend_direction?.toFixed(4) ?? "—"} />
            <div>
              <p className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-500">Regime History</p>
              <ForecastLineChart series={regimeHistorySeries} color="#0891b2" />
            </div>
          </div>
        ) : (
          <p className="text-sm text-slate-400">No regime data yet.</p>
        )}
      </Card>

      <Card title="Volatility Outlook">
        {activeSignal ? (
          <div className="space-y-3">
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
              <StatTile
                label="Volatility Forecast"
                value={
                  activeSignal.volatility_forecast !== null
                    ? `${(activeSignal.volatility_forecast * 100).toFixed(1)}%`
                    : "—"
                }
              />
              <StatTile
                label="Forward Volatility"
                value={
                  activeSignal.forward_volatility !== null
                    ? `${(activeSignal.forward_volatility * 100).toFixed(1)}%`
                    : "—"
                }
              />
              <StatTile
                label="Anomaly Score"
                value={activeSignal.anomaly_score !== null ? activeSignal.anomaly_score.toFixed(3) : "—"}
              />
            </div>
            <div>
              <p className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-500">
                Forward Volatility History
              </p>
              <ForecastLineChart
                series={volatilityHistorySeries}
                labels={volatilityHistoryDates}
                valueFormatter={formatVolPct}
              />
              {volatilityHistorySeries.length > 0 && (
                <VolatilitySummary
                  annualizedVolatility={volatilityHistorySeries[volatilityHistorySeries.length - 1]}
                />
              )}
            </div>
          </div>
        ) : (
          <p className="text-sm text-slate-400">No volatility data yet.</p>
        )}
      </Card>

      <Card title="Factor Drift">
        <GroupAttributionChart data={factorDriftEntries} />
      </Card>

      <Card title="Correlation & Stress">
        {activeSignal ? (
          <div className="space-y-3">
            <StatTile
              label="Correlation Spike Probability"
              value={
                activeSignal.correlation_spike_prob !== null
                  ? `${(activeSignal.correlation_spike_prob * 100).toFixed(0)}%`
                  : "—"
              }
            />
            {activeSignal.stress_impact && (
              <div>
                <p className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-500">
                  Last stress test: {activeSignal.stress_impact.shock_symbol}{" "}
                  {(activeSignal.stress_impact.shock_pct * 100).toFixed(0)}% → portfolio{" "}
                  {(activeSignal.stress_impact.portfolio_impact_pct * 100).toFixed(2)}%
                </p>
                <Table
                  rows={Object.entries(activeSignal.stress_impact.position_impacts).map(([symbol, impact]) => ({
                    symbol,
                    impact,
                  }))}
                  rowKey={(row) => row.symbol}
                  columns={[
                    { key: "symbol", header: "Symbol", render: (r) => r.symbol },
                    { key: "impact", header: "Impact", render: (r) => `${(r.impact * 100).toFixed(2)}%` },
                  ]}
                />
              </div>
            )}
          </div>
        ) : (
          <p className="text-sm text-slate-400">No stress data yet.</p>
        )}
      </Card>

      <Card title="ML Signals">
        {activeSignal && activeSignal.ml_prob_up !== null && activeSignal.ml_prob_down !== null ? (
          <div className="space-y-3">
            <MLSignalGauge probabilityUp={activeSignal.ml_prob_up} probabilityDown={activeSignal.ml_prob_down} />
            <StatTile
              label="Anomaly Score"
              value={activeSignal.anomaly_score !== null ? activeSignal.anomaly_score.toFixed(3) : "—"}
            />
          </div>
        ) : (
          <p className="text-sm text-slate-400">No ML signal data yet.</p>
        )}
      </Card>

      <Card title="Predictive Portfolio Risk">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <StatTile
            label="Expected Drawdown"
            value={activeSignal?.expected_drawdown != null ? `${(activeSignal.expected_drawdown * 100).toFixed(1)}%` : "—"}
          />
          <StatTile
            label="Forward Volatility (this asset)"
            value={activeSignal?.forward_volatility != null ? `${(activeSignal.forward_volatility * 100).toFixed(1)}%` : "—"}
          />
        </div>
        <div className="mt-4">
          <p className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-500">
            Forward Volatility by Asset
          </p>
          <GroupAttributionChart data={forwardVolatilityByAsset} />
        </div>
        <p className="mt-3 text-xs text-slate-500">
          For the full cross-asset forward covariance heatmap, see{" "}
          <Link to="/predict/portfolio-risk" className="text-brand-600 underline">
            Predictive Portfolio Risk
          </Link>
          .
        </p>
      </Card>

      <Card title="Actionable Insights">
        {summary ? (
          <div className="space-y-3">
            <p className="text-sm text-slate-700">{summary.regime_summary}</p>
            <p className="text-sm text-slate-700">{summary.volatility_outlook}</p>
            <p className="text-sm text-slate-700">{summary.factor_drift_summary}</p>
            <p className="text-sm text-slate-700">{summary.ml_signal_summary}</p>
            <p className="text-sm text-slate-700">{summary.forward_risk_summary}</p>
            <ul className="list-disc space-y-1 pl-5 text-sm text-slate-800">
              {summary.top_recommendations.map((rec, i) => (
                <li key={i}>{rec}</li>
              ))}
            </ul>
          </div>
        ) : (
          <p className="text-sm text-slate-400">No AI summary yet.</p>
        )}
      </Card>
    </div>
  );
}
