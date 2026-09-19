import { useMemo, useState } from "react";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { StatTile } from "../components/ui/StatTile";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { ForecastLineChart } from "../components/predictive/ForecastLineChart";
import { GroupAttributionChart } from "../components/attribution/GroupAttributionChart";
import { AlphaLeaderboard } from "../components/performance/AlphaLeaderboard";
import { MLConfusionMatrix } from "../components/performance/MLConfusionMatrix";
import { Table } from "../components/ui/Table";
import { useAccounts } from "../hooks/usePortfolio";
import { useSignalPerformance } from "../hooks/useSignalPerformance";
import { useBacktest } from "../hooks/useBacktest";
import type { SignalMetricsPayload } from "../api/types";

function formatPercent(value: number | null | undefined): string {
  return value !== null && value !== undefined ? `${(value * 100).toFixed(1)}%` : "—";
}

export function SignalIntelligencePage() {
  const { accounts } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const { today, history, metrics, rankings, analysis, loading, runningEvaluation, error, connected, runNow } =
    useSignalPerformance(accountId);
  const { results: backtestResults, runningBacktest, error: backtestError, runBacktest } = useBacktest();
  const [selectedAsset, setSelectedAsset] = useState<string | null>(null);

  const assets = useMemo(() => rankings.map((r) => r.asset), [rankings]);
  const activeAsset = selectedAsset ?? assets[0] ?? today[0]?.asset ?? null;

  const metricsHistoryForAsset = useMemo(
    () =>
      metrics
        .filter((m) => m.asset === activeAsset)
        .slice()
        .reverse(),
    [metrics, activeAsset],
  );
  const latestMetrics: SignalMetricsPayload | null = metricsHistoryForAsset.at(-1)?.metrics ?? null;

  const performanceHistoryForAsset = useMemo(
    () =>
      history
        .filter((p) => p.asset === activeAsset)
        .slice()
        .reverse(),
    [history, activeAsset],
  );

  const hitRateSeries = metricsHistoryForAsset.map((m) => m.metrics.hit_rate_1d ?? 0);
  const forecastErrorSeries = performanceHistoryForAsset.map((p) => p.error ?? 0);
  const alphaScoreSeries = metricsHistoryForAsset.map((m) => m.metrics.alpha_score ?? 0);
  const rollingAlphaSeries = performanceHistoryForAsset.map((p) => p.alpha_contribution ?? 0);

  const regimePerformanceData = analysis?.regime_performance ?? {};

  const factorDriftByAsset = useMemo(() => {
    const latestByAsset = new Map<string, number>();
    for (const asset of assets) {
      const rows = metrics.filter((m) => m.asset === asset);
      const latest = rows[0]; // already sorted asset ASC, date DESC by the backend
      if (latest?.metrics.factor_drift_error != null) {
        latestByAsset.set(asset, latest.metrics.factor_drift_error);
      }
    }
    return Object.fromEntries(latestByAsset);
  }, [metrics, assets]);

  const volatilityModelErrors = latestMetrics
    ? Object.fromEntries(
        Object.entries(latestMetrics.volatility_model_errors)
          .filter(([, value]) => value !== null)
          .map(([model, value]) => [model.toUpperCase(), value as number]),
      )
    : {};

  const alphaContributionByAsset = useMemo(() => {
    const totals = new Map<string, number>();
    for (const row of history) {
      if (row.alpha_contribution != null) {
        totals.set(row.asset, (totals.get(row.asset) ?? 0) + row.alpha_contribution);
      }
    }
    return Object.fromEntries(totals);
  }, [history]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">Signal Intelligence</h1>
        <div className="flex items-center gap-3">
          <span className={`text-xs font-medium ${connected ? "text-green-600" : "text-red-600"}`}>
            {connected ? "● Live" : "○ Disconnected"}
          </span>
          <AccountSelector accounts={accounts} selectedId={accountId} onChange={setAccountId} />
          <Button onClick={runNow} disabled={!accountId || runningEvaluation}>
            {runningEvaluation ? "Evaluating…" : "Run Evaluation Now"}
          </Button>
        </div>
      </div>

      {error && <ErrorBanner message={error.message} />}
      {!loading && accountId && rankings.length === 0 && (
        <ErrorBanner message='No evaluated signals yet. Click "Run Evaluation Now" — this requires both daily-intelligence signals and ingested price history for the days that follow them (see the backend README).' />
      )}

      {assets.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {assets.map((asset) => (
            <button
              key={asset}
              type="button"
              onClick={() => setSelectedAsset(asset)}
              className={`rounded-full border px-3 py-1 text-xs font-medium ${
                asset === activeAsset ? "border-brand-600 bg-brand-50 text-brand-700" : "border-slate-300 text-slate-600"
              }`}
            >
              {asset}
            </button>
          ))}
        </div>
      )}

      <Card title="Accuracy Overview">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <StatTile label="Hit Rate (1d)" value={formatPercent(latestMetrics?.hit_rate_1d)} />
          <StatTile label="MAE (Volatility Forecast)" value={formatPercent(latestMetrics?.mae)} />
          <StatTile label="Alpha Score" value={latestMetrics?.alpha_score?.toFixed(3) ?? "—"} />
        </div>
        <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div>
            <p className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-500">Hit Rate (1d) Over Time</p>
            <ForecastLineChart series={hitRateSeries} color="#16a34a" />
          </div>
          <div>
            <p className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-500">Forecast Error Over Time</p>
            <ForecastLineChart series={forecastErrorSeries} color="#dc2626" />
          </div>
          <div>
            <p className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-500">Alpha Score Over Time</p>
            <ForecastLineChart series={alphaScoreSeries} color="#2f59c4" />
          </div>
        </div>
      </Card>

      <Card title="Signal Leaderboard">
        <AlphaLeaderboard rankings={rankings} />
      </Card>

      <Card title="Real Backtest Validation">
        <p className="mb-3 text-xs text-slate-500">
          A genuine walk-forward backtest of the ML signal against real historical price data — retrained fresh for
          every day tested, using only data available before that day, then compared against two honest baselines
          (a coin flip, and always predicting "up"). This is a different, more rigorous check than the "Hit Rate"
          numbers above, which track this signal's live day-to-day accuracy rather than a full historical replay.
          See the backend README's backtesting design notes for how a real run against 2 years of data actually
          turned out — it isn't uniformly good news, and that's the point of running it.
        </p>
        <div className="mb-3">
          <Button
            variant="secondary"
            onClick={() => runBacktest(assets.length > 0 ? assets : ["AAPL"])}
            disabled={runningBacktest}
          >
            {runningBacktest ? "Running Backtest…" : "Run Backtest (up to 5 tracked assets)"}
          </Button>
        </div>
        {backtestError && <ErrorBanner message={backtestError.message} />}
        <Table
          rows={backtestResults}
          rowKey={(row) => `${row.symbol}-${row.model_type}`}
          emptyMessage='No backtest has been run yet. Click "Run Backtest" above, or run `python -m app.backtesting.cli run` for the full ticker universe.'
          columns={[
            { key: "symbol", header: "Symbol", render: (row) => <span className="font-medium">{row.symbol}</span> },
            {
              key: "hit_rate",
              header: "Hit Rate",
              render: (row) => (row.hit_rate !== null ? formatPercent(row.hit_rate) : "—"),
            },
            {
              key: "vs_random",
              header: "Beats Random",
              render: (row) =>
                row.beats_random_baseline === null ? (
                  "—"
                ) : (
                  <span className={row.beats_random_baseline ? "text-green-600" : "text-red-600"}>
                    {row.beats_random_baseline ? "Yes" : "No"}
                  </span>
                ),
            },
            {
              key: "vs_always_up",
              header: "Beats Always-Up",
              render: (row) =>
                row.beats_always_up_baseline === null ? (
                  "—"
                ) : (
                  <span className={row.beats_always_up_baseline ? "text-green-600" : "text-red-600"}>
                    {row.beats_always_up_baseline ? "Yes" : "No"}
                  </span>
                ),
            },
            { key: "sample_size", header: "Days Tested", render: (row) => row.sample_size },
            {
              key: "range",
              header: "Date Range",
              render: (row) =>
                row.date_range_start && row.date_range_end ? `${row.date_range_start} to ${row.date_range_end}` : row.reason ?? "—",
            },
          ]}
        />
      </Card>

      <Card title="Regime-Specific Performance">
        <p className="mb-3 text-xs text-slate-500">Hit rate by realized market regime, across every evaluated asset.</p>
        <GroupAttributionChart data={regimePerformanceData} />
      </Card>

      <Card title="Factor Drift Accuracy">
        <p className="mb-3 text-xs text-slate-500">
          Tracking error between the predicted "market" factor drift score and the realized move magnitude, per
          asset. This platform's factor model tracks a single market factor today (see the backend README) — this
          is factor-specific down to that granularity, not per-sector or per-style.
        </p>
        <GroupAttributionChart data={factorDriftByAsset} />
      </Card>

      <Card title="ML Signal Performance">
        {latestMetrics ? (
          <div className="space-y-4">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <StatTile label="ML Precision" value={formatPercent(latestMetrics.ml_precision)} />
              <StatTile label="ML Recall" value={formatPercent(latestMetrics.ml_recall)} />
              <StatTile label="Directional Accuracy (Trend)" value={formatPercent(latestMetrics.directional_accuracy)} />
            </div>
            <MLConfusionMatrix matrix={latestMetrics.ml_confusion_matrix} />
          </div>
        ) : (
          <p className="text-sm text-slate-400">No ML signal data yet for this asset.</p>
        )}
      </Card>

      <Card title="Volatility Forecast Error">
        <p className="mb-3 text-xs text-slate-500">
          Absolute forecast error vs. realized volatility for GARCH (the model daily signals are generated with),
          plus best-effort EWMA/EGARCH refits on the same pre-signal price history, for comparison.
        </p>
        <GroupAttributionChart data={volatilityModelErrors} />
      </Card>

      <Card title="Portfolio-Level Alpha">
        <div>
          <p className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-500">
            Total Alpha Contribution by Asset
          </p>
          <GroupAttributionChart data={alphaContributionByAsset} />
        </div>
        <div className="mt-4">
          <p className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-500">
            Rolling Alpha Contribution ({activeAsset ?? "—"})
          </p>
          <ForecastLineChart series={rollingAlphaSeries} color="#7c3aed" />
        </div>
      </Card>

      <Card title="AI Alpha Analyst">
        {analysis ? (
          <div className="space-y-2 text-sm text-slate-700">
            <p>{analysis.narrative}</p>
            <p className="text-xs text-slate-500">
              Top alpha contributors:{" "}
              {analysis.top_alpha_contributors.length > 0 ? analysis.top_alpha_contributors.join(", ") : "none yet"}
            </p>
          </div>
        ) : (
          <p className="text-sm text-slate-400">No AI analysis yet.</p>
        )}
      </Card>
    </div>
  );
}
