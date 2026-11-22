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
    .slice(0, 5)
    .map((p) => p.symbol);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Daily Intelligence</h1>
          <p className="text-sm text-slate-500">Today’s portfolio conditions, attention items, and multi-factor analysis</p>
        </div>
        {accountsLoading ? <Spinner /> : <AccountSelector accounts={accounts} selectedId={accountId} onChange={setAccountId} />}
      </div>

      {positionsError && <ErrorBanner message={positionsError.message} />}

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        <StatTile
          label="Current Value"
          value={formatNumber(summary.current_value, { maximumFractionDigits: 0 })}
        />
        <StatTile
          label="Unrealised P&L"
          value={`${formatNumber(summary.unrealized_pnl, { maximumFractionDigits: 0 })} (${(summary.unrealized_pnl_pct * 100).toFixed(1)}%)`}
          valueClassName={summary.unrealized_pnl > 0 ? "text-green-600" : summary.unrealized_pnl < 0 ? "text-red-600" : undefined}
        />
        <StatTile label="Positions" value={String(summary.positions.length)} />
        <StatTile label="Attention Items" value={String(signals?.attention?.length ?? 0)} />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 space-y-6">
          <Card title="Attention & Health">
            {signalsLoading ? <Spinner /> : <AttentionList signals={signals} />}
          </Card>

          <Card title="Focus Analysis">
            <div className="mb-3 flex flex-wrap items-center gap-2">
              <span className="text-sm text-slate-600">Quick focus:</span>
              {topSymbols.map((sym) => (
                <button
                  key={sym}
                  type="button"
                  onClick={() => setFocusSymbol(sym)}
                  className={`rounded-full border px-3 py-1 text-xs font-medium ${
                    focusSymbol === sym
                      ? "border-brand-600 bg-brand-50 text-brand-700"
                      : "border-slate-300 text-slate-600"
                  }`}
                >
                  {sym}
                </button>
              ))}
              <input
                type="text"
                placeholder="Or type symbol"
                value={focusSymbol}
                onChange={(e) => setFocusSymbol(e.target.value.toUpperCase())}
                className="w-28 rounded border px-2 py-1 text-sm"
              />
            </div>
            {focusSymbol ? (
              <HoldingsAnalysisCard symbol={focusSymbol} accountId={accountId} />
            ) : (
              <p className="text-sm text-slate-400">Select a holding or enter a symbol to run multi-factor analysis.</p>
            )}
          </Card>
        </div>

        <div className="space-y-6">
          <WeeklyReportCard accountId={accountId} />

          <Card title="Quick Links">
            <div className="space-y-2 text-sm">
              <Link to="/holdings" className="block text-brand-600 hover:underline">
                Full Holdings & Signals
              </Link>
              <Link to="/hidden-gems" className="block text-brand-600 hover:underline">
                Hidden Gems Scanner
              </Link>
              <Link to="/langgraph-analysis" className="block text-brand-600 hover:underline">
                LangGraph Analysis
              </Link>
              <Link to="/weekly-report" className="block text-brand-600 hover:underline">
                Weekly Report
              </Link>
              <Link to="/alerts" className="block text-brand-600 hover:underline">
                Alerts & Health
              </Link>
            </div>
          </Card>
        </div>
      </div>

      <p className="text-xs text-slate-400">
        Descriptive conditions based on available data. Not investment advice.
      </p>
    </div>
  );
}
