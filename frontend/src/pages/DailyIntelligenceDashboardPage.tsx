import { useState } from "react";
import { Link } from "react-router-dom";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { AttentionList } from "../components/portfolio/AttentionList";
import { HoldingsAnalysisCard } from "../components/ai/HoldingsAnalysisCard";
import { WeeklyReportCard } from "../components/ai/WeeklyReportCard";
import { Card } from "../components/ui/Card";
import { StatTile } from "../components/ui/StatTile";
import { Spinner } from "../components/ui/Spinner";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { useAccounts, usePortfolioSignals, usePositionsSummary } from "../hooks/usePortfolio";
import { formatNumber } from "../market/format";

export function DailyIntelligenceDashboardPage() {
  const { accounts, loading: accountsLoading } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const { summary, loading: positionsLoading, error: positionsError } = usePositionsSummary(accountId ?? undefined);
  const { signals, loading: signalsLoading } = usePortfolioSignals(accountId ?? undefined);
  const [focusSymbol, setFocusSymbol] = useState<string>("");

  const topSymbols = summary.positions
    .slice()
    .sort((a, b) => (b.current_value ?? 0) - (a.current_value ?? 0))
    .slice(0, 6)
    .map((p) => p.symbol);

  const attentionCount = signals?.attention?.length ?? 0;
  const regime = signals?.market_regime;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">Daily Intelligence</h1>
          <p className="mt-1 text-sm text-slate-500">
            Portfolio snapshot, attention items, and multi-factor conditions for today.
          </p>
        </div>
        <div className="flex items-center gap-3">
          {accountsLoading ? <Spinner /> : <AccountSelector accounts={accounts} selectedId={accountId} onChange={setAccountId} />}
        </div>
      </div>

      {positionsError && <ErrorBanner message={positionsError.message} />}

      {!accountId && (
        <Card>
          <p className="text-sm text-slate-500">Select an account to see today’s intelligence.</p>
        </Card>
      )}

      {accountId && (
        <>
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            <StatTile
              label="Current Value"
              value={positionsLoading ? "…" : formatNumber(summary.current_value, { maximumFractionDigits: 0 })}
            />
            <StatTile
              label="Unrealised P&L"
              value={
                positionsLoading
                  ? "…"
                  : `${formatNumber(summary.unrealized_pnl, { maximumFractionDigits: 0 })} (${(summary.unrealized_pnl_pct * 100).toFixed(1)}%)`
              }
              valueClassName={
                !positionsLoading && summary.unrealized_pnl > 0
                  ? "text-green-600"
                  : !positionsLoading && summary.unrealized_pnl < 0
                    ? "text-red-600"
                    : undefined
              }
            />
            <StatTile label="Positions" value={positionsLoading ? "…" : String(summary.positions.length)} />
            <StatTile
              label="Attention"
              value={signalsLoading ? "…" : String(attentionCount)}
              valueClassName={attentionCount > 0 ? "text-amber-600" : undefined}
            />
          </div>

          {regime && (
            <div className="rounded-xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-700 shadow-sm">
              Market regime:{" "}
              <strong className={regime.risk_on ? "text-green-700" : "text-red-700"}>{regime.state}</strong>
              <span className="text-slate-500"> — {regime.detail}</span>
            </div>
          )}

          <div className="grid gap-6 lg:grid-cols-3">
            <div className="space-y-6 lg:col-span-2">
              <Card title="Attention & Health">
                {signalsLoading ? (
                  <Spinner />
                ) : (
                  <AttentionList signals={signals} />
                )}
              </Card>

              <Card title="Focus Analysis">
                <p className="mb-3 text-xs text-slate-500">
                  Run a multi-factor descriptive analysis on a holding or any symbol.
                </p>
                <div className="mb-4 flex flex-wrap items-center gap-2">
                  {topSymbols.length > 0 && (
                    <span className="text-xs font-medium uppercase tracking-wide text-slate-400">Largest holdings:</span>
                  )}
                  {topSymbols.map((sym) => (
                    <button
                      key={sym}
                      type="button"
                      onClick={() => setFocusSymbol(sym)}
                      className={`rounded-full border px-3 py-1 text-xs font-medium transition ${
                        focusSymbol === sym
                          ? "border-brand-600 bg-brand-50 text-brand-700"
                          : "border-slate-300 text-slate-600 hover:bg-slate-50"
                      }`}
                    >
                      {sym}
                    </button>
                  ))}
                  <input
                    type="text"
                    placeholder="Symbol"
                    value={focusSymbol}
                    onChange={(e) => setFocusSymbol(e.target.value.toUpperCase())}
                    className="w-24 rounded-lg border border-slate-300 px-2.5 py-1 text-sm"
                  />
                </div>
                {focusSymbol ? (
                  <HoldingsAnalysisCard symbol={focusSymbol} accountId={accountId} />
                ) : (
                  <p className="text-sm text-slate-400">Select a symbol above to see conditions.</p>
                )}
              </Card>
            </div>

            <div className="space-y-6">
              <WeeklyReportCard accountId={accountId} />

              <Card title="Explore further">
                <div className="space-y-2 text-sm">
                  <Link to="/holdings" className="block rounded-lg px-2 py-1.5 text-slate-700 hover:bg-slate-50 hover:text-brand-700">
                    Holdings & Signals
                  </Link>
                  <Link to="/hidden-gems" className="block rounded-lg px-2 py-1.5 text-slate-700 hover:bg-slate-50 hover:text-brand-700">
                    Hidden Gems Scanner
                  </Link>
                  <Link to="/langgraph-analysis" className="block rounded-lg px-2 py-1.5 text-slate-700 hover:bg-slate-50 hover:text-brand-700">
                    LangGraph Analysis
                  </Link>
                  <Link to="/weekly-report" className="block rounded-lg px-2 py-1.5 text-slate-700 hover:bg-slate-50 hover:text-brand-700">
                    Weekly Report
                  </Link>
                  <Link to="/alerts" className="block rounded-lg px-2 py-1.5 text-slate-700 hover:bg-slate-50 hover:text-brand-700">
                    Alerts & Health
                  </Link>
                  <Link to="/daily-intelligence" className="block rounded-lg px-2 py-1.5 text-slate-700 hover:bg-slate-50 hover:text-brand-700">
                    Predictive Daily Intelligence
                  </Link>
                </div>
              </Card>
            </div>
          </div>

          <p className="text-center text-xs text-slate-400">
            Descriptive statistical conditions only. Not investment advice.
          </p>
        </>
      )}
    </div>
  );
}
