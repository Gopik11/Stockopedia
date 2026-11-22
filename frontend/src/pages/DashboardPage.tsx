import { useMemo, useState } from "react";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { PositionsTable } from "../components/portfolio/PositionsTable";
import { StatTile } from "../components/ui/StatTile";
import { Spinner } from "../components/ui/Spinner";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { useAccounts, usePortfolioSignals, usePositionsSummary } from "../hooks/usePortfolio";
import { AttentionList } from "../components/portfolio/AttentionList";
import { useRealizedSummary } from "../hooks/useTax";
import { useLangGraphAccess } from "../hooks/useLangGraphAccess";
import { FocusAnalysisCard } from "../components/ai/FocusAnalysisCard";
import { WeeklyReportCard } from "../components/ai/WeeklyReportCard";
import { formatNumber } from "../market/format";

export function DashboardPage() {
  const { accounts, loading: accountsLoading, error: accountsError } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const {
    summary,
    loading: positionsLoading,
    error: positionsError,
  } = usePositionsSummary(accountId ?? undefined);
  const { summary: realized } = useRealizedSummary(undefined, accountId ?? undefined);
  const { signals } = usePortfolioSignals(accountId ?? undefined);
  const langGraph = useLangGraphAccess();

  const distinctSymbols = useMemo(
    () => new Set(summary.positions.map((p) => p.symbol)).size,
    [summary.positions],
  );

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-slate-900">Dashboard</h1>
        {accountsLoading ? (
          <Spinner />
        ) : (
          <AccountSelector accounts={accounts} selectedId={accountId} onChange={setAccountId} />
        )}
      </div>

      {accountsError && <ErrorBanner message={accountsError.message} />}
      {positionsError && <ErrorBanner message={positionsError.message} />}

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
        <StatTile label="Positions" value={String(summary.positions.length)} />
        <StatTile label="Distinct Symbols" value={String(distinctSymbols)} />
        <StatTile
          label="Invested Value"
          value={formatNumber(summary.invested_value, { maximumFractionDigits: 2 })}
        />
        <StatTile
          label="Current Value"
          value={formatNumber(summary.current_value, { maximumFractionDigits: 2 })}
        />
        <StatTile
          label="Unrealised P&L"
          value={`${formatNumber(summary.unrealized_pnl, { maximumFractionDigits: 2 })} (${(summary.unrealized_pnl_pct * 100).toFixed(2)}%)`}
          valueClassName={summary.unrealized_pnl > 0 ? "text-green-600" : summary.unrealized_pnl < 0 ? "text-red-600" : undefined}
        />
        <StatTile
          label={`Realised P&L${realized ? ` · ${realized.year_label}` : ""}`}
          value={realized ? formatNumber(realized.total, { maximumFractionDigits: 2 }) : "—"}
          valueClassName={realized && realized.total > 0 ? "text-green-600" : realized && realized.total < 0 ? "text-red-600" : undefined}
          hint={realized ? `${realized.short_term_label} ${formatNumber(realized.short_term, { maximumFractionDigits: 2 })} · ${realized.long_term_label} ${formatNumber(realized.long_term, { maximumFractionDigits: 2 })}` : undefined}
        />
      </div>

      <AttentionList signals={signals} />

      {/* LangGraph analysis, only where it works: the weekly report needs the
          deployment to enable LangGraph; the focus analysis also reads
          research data (Lab plan + the market's research feature). */}
      {langGraph.enabled && (
        <div className={langGraph.research ? "grid gap-6 lg:grid-cols-3" : undefined}>
          {langGraph.research && (
            <div className="lg:col-span-2">
              <FocusAnalysisCard positions={summary.positions} accountId={accountId} />
            </div>
          )}
          <WeeklyReportCard accountId={accountId} />
        </div>
      )}

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">Positions</h2>
        {positionsLoading ? (
          <Spinner />
        ) : (
          <PositionsTable positions={summary.positions} accountId={accountId} signals={signals?.positions ?? null} />
        )}
      </div>
    </div>
  );
}
