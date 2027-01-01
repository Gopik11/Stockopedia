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
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="mb-1 text-[10px] font-bold uppercase tracking-[.2em] text-indigo-500">Your investment command centre</p>
          <h1 className="text-3xl font-semibold tracking-tight text-[#15213d]">Dashboard</h1>
          <p className="mt-1 text-sm text-slate-500">A clear view of portfolio health, exposure and the signals that need attention.</p>
        </div>
        {accountsLoading ? (
          <Spinner />
        ) : (
          <AccountSelector accounts={accounts} selectedId={resolvedAccountId} onChange={setAccountId} />
        )}
      </div>

      {accountsError && <ErrorBanner message={accountsError.message} />}
      {positionsError && <ErrorBanner message={positionsError.message} />}

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6">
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

      <div className="nx-panel overflow-hidden p-5 sm:p-6">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div>
            <p className="nx-eyebrow">Portfolio holdings</p>
            <h2 className="mt-1 text-base font-semibold tracking-tight text-[#15213d]">Positions</h2>
          </div>
          <span className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-[10px] font-semibold text-slate-500">{summary.positions.length} holdings</span>
        </div>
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
