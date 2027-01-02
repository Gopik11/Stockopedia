import { useEffect, useMemo, useRef, useState } from "react";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { StatTile } from "../components/ui/StatTile";
import { Table } from "../components/ui/Table";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { GroupAttributionChart } from "../components/attribution/GroupAttributionChart";
import { useAccounts } from "../hooks/usePortfolio";
import { useWeeklyReport } from "../hooks/useWeeklyReport";
import { WeeklyReportCard } from "../components/ai/WeeklyReportCard";
import { useLangGraphAccess } from "../hooks/useLangGraphAccess";

function formatPercent(value: number | null | undefined): string {
  return value !== null && value !== undefined ? `${(value * 100).toFixed(2)}%` : "—";
}

function formatSignedPercent(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  const sign = value >= 0 ? "+" : "";
  return `${sign}${(value * 100).toFixed(2)}%`;
}

export function WeeklyReportPage() {
  const langGraph = useLangGraphAccess();
  const { accounts } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const didAutoSelectAccount = useRef(false);
  useEffect(() => {
    if (!didAutoSelectAccount.current && accounts.length > 0) {
      setAccountId(accounts[0].id);
      didAutoSelectAccount.current = true;
    }
  }, [accounts]);
  const { latest, history, analysis, loading, runningReport, error, connected, runNow } = useWeeklyReport(accountId);

  const report = latest?.report ?? null;

  const contributorsChartData = useMemo(() => {
    if (!report) return {};
    const entries: Record<string, number> = {};
    for (const entry of report.contributors.top) entries[entry.asset] = entry.contribution;
    for (const entry of report.contributors.bottom) entries[entry.asset] = entry.contribution;
    return entries;
  }, [report]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">Weekly Report</h1>
        <div className="flex items-center gap-3">
          <span className={`text-xs font-medium ${connected ? "text-green-600" : "text-red-600"}`}>
            {connected ? "● Live updates connected" : "○ Live updates unavailable"}
          </span>
          <AccountSelector accounts={accounts} selectedId={accountId} onChange={setAccountId} />
          <Button onClick={runNow} disabled={!accountId || runningReport}>
            {runningReport ? "Generating…" : "Generate Report Now"}
          </Button>
        </div>
      </div>

      {error && <ErrorBanner message={error.message} />}
      {!loading && accountId && !report && (
        <ErrorBanner message='No weekly report yet. Click "Generate Report Now" — a meaningful report needs open positions, ingested price history for the week, and at least one day of daily-intelligence signals (see the backend README).' />
      )}

      {report && (
        <p className="text-sm text-slate-500">
          Week of {report.week_start} to {report.week_end}
        </p>
      )}

      {langGraph.enabled && <WeeklyReportCard accountId={accountId} />}

      {report && (
        <Card title="Report Data Coverage">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <StatTile label="Open holdings" value={String(report.holdings.length)} />
            <StatTile
              label="Holdings with weekly prices"
              value={String(report.holdings.filter((holding) => holding.weekly_return !== null).length)}
            />
            <StatTile label="Signal observations" value={String(report.signal_performance.sample_size)} />
          </div>
          {report.holdings.length === 0 ? (
            <p className="mt-3 text-sm text-amber-700">
              This account has no open holdings for the selected report period. Add or import holdings to calculate portfolio returns and contributors.
            </p>
          ) : report.holdings.every((holding) => holding.weekly_return === null) ? (
            <p className="mt-3 text-sm text-amber-700">
              Holdings exist, but weekly price history is missing or insufficient for this period. Import or ingest historical prices before regenerating the report.
            </p>
          ) : null}
          {report.risk_and_regime.regime_history.length === 0 && report.signal_performance.sample_size === 0 && (
            <p className="mt-2 text-sm text-amber-700">
              No daily-intelligence signals or evaluated signal observations were stored for this week. Signal performance, regime and factor metrics cannot be calculated without them.
            </p>
          )}
        </Card>
      )}

      <Card title="Weekly Summary">
        {report ? (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatTile label="Total Portfolio Return" value={formatSignedPercent(report.summary.total_return)} />
            <StatTile
              label="Volatility Change"
              value={formatSignedPercent(report.summary.volatility_change)}
              hint={`Avg: ${formatPercent(report.summary.volatility_forecast_avg)}`}
            />
            <StatTile label="Dominant Regime" value={report.summary.dominant_regime ?? "—"} />
            <StatTile
              label="Alpha Score Change"
              value={report.summary.alpha_score_change?.toFixed(3) ?? "—"}
              hint={`Avg: ${report.summary.alpha_score_avg?.toFixed(3) ?? "—"}`}
            />
          </div>
        ) : (
          <p className="text-sm text-slate-400">No weekly summary yet.</p>
        )}
      </Card>

      <Card title="Top Contributors">
        {report && (report.contributors.top.length > 0 || report.contributors.bottom.length > 0) ? (
          <div className="space-y-4">
            <GroupAttributionChart data={contributorsChartData} />
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div>
                <p className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-500">Best</p>
                <ul className="space-y-1 text-sm text-slate-700">
                  {report.contributors.top.map((entry) => (
                    <li key={entry.asset}>
                      {entry.asset}: {formatSignedPercent(entry.contribution)}
                    </li>
                  ))}
                </ul>
              </div>
              <div>
                <p className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-500">Worst</p>
                <ul className="space-y-1 text-sm text-slate-700">
                  {report.contributors.bottom.map((entry) => (
                    <li key={entry.asset}>
                      {entry.asset}: {formatSignedPercent(entry.contribution)}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          </div>
        ) : (
          <p className="text-sm text-slate-400">No contributor data yet.</p>
        )}
      </Card>

      <Card title="Signal Performance">
        {report ? (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <StatTile label="Weekly Hit Rate" value={formatPercent(report.signal_performance.hit_rate)} />
            <StatTile label="Weekly Alpha" value={report.signal_performance.alpha?.toFixed(3) ?? "—"} />
            <StatTile label="ML Precision" value={formatPercent(report.signal_performance.ml_precision)} />
            <StatTile label="ML Recall" value={formatPercent(report.signal_performance.ml_recall)} />
          </div>
        ) : (
          <p className="text-sm text-slate-400">No signal performance data yet.</p>
        )}
      </Card>

      <Card title="Risk & Regime">
        {report ? (
          <div className="space-y-4">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <StatTile label="Stress Events" value={String(report.risk_and_regime.stress_events)} />
              <StatTile label="Correlation Spikes" value={String(report.risk_and_regime.correlation_spike_events)} />
              <StatTile
                label="Expected Drawdown (avg)"
                value={formatPercent(report.risk_and_regime.expected_drawdown_avg)}
              />
              <StatTile
                label="Drawdown Change"
                value={formatSignedPercent(report.risk_and_regime.expected_drawdown_change)}
              />
            </div>
            <div>
              <p className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-500">Regime Transitions</p>
              <Table
                rows={report.risk_and_regime.regime_transitions}
                rowKey={(row) => `${row.date}-${row.from}-${row.to}`}
                emptyMessage="No regime transitions this week."
                columns={[
                  { key: "date", header: "Date", render: (row) => row.date },
                  { key: "from", header: "From", render: (row) => row.from },
                  { key: "to", header: "To", render: (row) => row.to },
                ]}
              />
            </div>
          </div>
        ) : (
          <p className="text-sm text-slate-400">No risk & regime data yet.</p>
        )}
      </Card>

      <Card title="Factor Drift">
        {report ? (
          <div className="space-y-3">
            <StatTile
              label="Average Drift Score"
              value={report.factor_drift.average_drift_score?.toFixed(3) ?? "—"}
            />
            <GroupAttributionChart data={report.factor_drift.drift_by_asset} />
          </div>
        ) : (
          <p className="text-sm text-slate-400">No factor drift data yet.</p>
        )}
      </Card>

      <Card title="AI Weekly Analyst">
        {analysis && analysis.week_start ? (
          <div className="space-y-3 text-sm text-slate-700">
            <p>{analysis.narrative_summary}</p>
            <div>
              <p className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-500">
                Top 3 Things to Know This Week
              </p>
              <ul className="list-disc space-y-1 pl-5">
                {analysis.top_three_this_week.map((item, i) => (
                  <li key={i}>{item}</li>
                ))}
              </ul>
            </div>
            <div>
              <p className="mb-1 text-xs font-medium uppercase tracking-wide text-slate-500">Recommended Actions</p>
              <ul className="list-disc space-y-1 pl-5">
                {analysis.recommended_actions.map((item, i) => (
                  <li key={i}>{item}</li>
                ))}
              </ul>
            </div>
            <p className="text-xs text-slate-500">{analysis.regime_outlook}</p>
            <p className="text-xs text-slate-500">{analysis.risk_commentary}</p>
          </div>
        ) : (
          <p className="text-sm text-slate-400">No AI weekly analysis yet.</p>
        )}
      </Card>

      {history.length > 1 && (
        <Card title="Report History">
          <ul className="space-y-1 text-sm text-slate-600">
            {history.map((entry) => (
              <li key={entry.id}>
                {entry.week_start} to {entry.week_end} — {formatSignedPercent(entry.report.summary.total_return)}
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}
