import { useEffect, useMemo, useState } from "react";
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
import { formatMoney as formatMarketMoney } from "../market/format";

function formatMoney(value: number): string {
  return formatMarketMoney(value, { maximumFractionDigits: 2 });
}

function pnlClass(value: number): string | undefined {
  if (value > 0) return "text-green-600";
  if (value < 0) return "text-red-600";
  return undefined;
}

export function DashboardPage() {
  const { accounts, loading: accountsLoading, error: accountsError } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  // Same pattern as Holdings / Alerts: prefer the first book so tiles load without a manual pick.
  const resolvedAccountId = accountId ?? accounts[0]?.id ?? null;
  useEffect(() => {
    if (accountId === null && accounts.length > 0) {
      setAccountId(accounts[0].id);
    }
  }, [accounts, accountId]);

  const {
    summary,
    loading: positionsLoading,
    error: positionsError,
  } = usePositionsSummary(resolvedAccountId ?? undefined);
  const { summary: realized } = useRealizedSummary(undefined, resolvedAccountId ?? undefined);
  const { signals } = usePortfolioSignals(resolvedAccountId ?? undefined);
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
          <AccountSelector accounts={accounts} selectedId={resolvedAccountId} onChange={setAccountId} />
        )}
      </div>

      {accountsError && <ErrorBanner message={accountsError.message} />}
      {positionsError && <ErrorBanner message={positionsError.message} />}

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
        <StatTile label="Positions" value={String(summary.positions.length)} />
        <StatTile label="Distinct Symbols" value={String(distinctSymbols)} />
        <StatTile label="Invested Value" value={formatMoney(summary.invested_value)} />
        <StatTile label="Current Value" value={formatMoney(summary.current_value)} />
        <StatTile
          label="Unrealised P&L"
          value={`${formatMoney(summary.unrealized_pnl)} (${(summary.unrealized_pnl_pct * 100).toFixed(2)}%)`}
          valueClassName={pnlClass(summary.unrealized_pnl)}
        />
        <StatTile
          label={`Realised P&L${realized ? ` · ${realized.year_label}` : ""}`}
          value={realized ? formatMoney(realized.total) : "—"}
          valueClassName={realized ? pnlClass(realized.total) : undefined}
          hint={
            realized
              ? `${realized.short_term_label} ${formatMoney(realized.short_term)} · ${realized.long_term_label} ${formatMoney(realized.long_term)}`
              : undefined
          }
        />
      </div>

      <AttentionList signals={signals} />

      {langGraph.enabled && (
        <div className={langGraph.research ? "grid gap-6 lg:grid-cols-3" : undefined}>
          {langGraph.research && (
            <div className="lg:col-span-2">
              <FocusAnalysisCard positions={summary.positions} accountId={resolvedAccountId} />
            </div>
          )}
          <WeeklyReportCard accountId={resolvedAccountId} />
        </div>
      )}

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-500">Positions</h2>
        {positionsLoading ? (
          <Spinner />
        ) : (
          <PositionsTable
            positions={summary.positions}
            accountId={resolvedAccountId}
            signals={signals?.positions ?? null}
          />
        )}
      </div>
    </div>
  );
}
