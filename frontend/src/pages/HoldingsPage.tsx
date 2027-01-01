import { useEffect, useState } from "react";
import { useAuth } from "../auth/useAuth";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { AccountList } from "../components/portfolio/AccountList";
import { CreateAccountForm } from "../components/portfolio/CreateAccountForm";
import { PositionsTable } from "../components/portfolio/PositionsTable";
import { TradeForm, toCreateTradeInput, type TradeFormValues } from "../components/portfolio/TradeForm";
import { EditTradeForm } from "../components/portfolio/EditTradeForm";
import { CsvUploadForm } from "../components/portfolio/CsvUploadForm";
import { ResearchScoresCard } from "../components/portfolio/ResearchScoresCard";
import { HoldingsAnalysisCard } from "../components/ai/HoldingsAnalysisCard";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { Spinner } from "../components/ui/Spinner";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { StatTile } from "../components/ui/StatTile";
import { Modal } from "../components/ui/Modal";
import {
  useAccounts,
  useCreateAccount,
  useCreateTrade,
  useCsvIngest,
  useDeleteTrade,
  usePortfolioSignals,
  usePositionsSummary,
  useTrades,
  useUpdateTrade,
} from "../hooks/usePortfolio";
import { TransactionsTable } from "../components/portfolio/TransactionsTable";
import { useLiveData } from "../hooks/useLiveData";
import type { LotMethod, RegistrationType, Trade, TradeType } from "../api/types";
import type { UpdateTradeInput } from "../api/portfolio";
import { formatMoney as formatMarketMoney } from "../market/format";
import { useMarket } from "../market/MarketProvider";
import { useRealizedSummary } from "../hooks/useTax";
import { useLangGraphAccess } from "../hooks/useLangGraphAccess";

function formatMoney(value: number): string {
  return formatMarketMoney(value, { maximumFractionDigits: 2 });
}

function formatSignedMoney(value: number): string {
  const sign = value > 0 ? "+" : "";
  return `${sign}${formatMoney(value)}`;
}

function formatSignedPct(value: number): string {
  const sign = value > 0 ? "+" : "";
  return `${sign}${(value * 100).toFixed(2)}%`;
}

function pnlValueClass(value: number): string {
  if (value > 0) return "text-green-600";
  if (value < 0) return "text-red-600";
  return "text-slate-900";
}

export function HoldingsPage() {
  const { entitlements } = useAuth();
  const market = useMarket();
  const langGraph = useLangGraphAccess();
  const { accounts, loading: accountsLoading, error: accountsError, refetch: refetchAccounts } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const resolvedAccountId = accountId ?? accounts[0]?.id ?? null;
  useEffect(() => {
    if (accountId === null && accounts.length > 0) {
      setAccountId(accounts[0].id);
    }
  }, [accounts, accountId]);
  const {
    summary,
    loading: summaryLoading,
    error: summaryError,
    refetch,
  } = usePositionsSummary(resolvedAccountId ?? undefined);
  const { submit } = useCreateTrade();
  const { submit: updateTrade } = useUpdateTrade();
  const { submit: deleteTrade, submitting: deleting } = useDeleteTrade();
  const { submit: createAccount } = useCreateAccount();
  const { upload } = useCsvIngest();
  const { trades, loading: tradesLoading, refetch: refetchTrades } = useTrades(resolvedAccountId ?? undefined);
  const { signals, refetch: refetchSignals } = usePortfolioSignals(resolvedAccountId ?? undefined);
  const { runningIngestion, error: ingestionError, runIngestion, results: ingestResults } = useLiveData();
  const { summary: realized, refetch: refetchRealized } = useRealizedSummary(undefined, resolvedAccountId ?? undefined);
  const failedFetches = (ingestResults ?? []).filter((r) => r.error);
  const [quickTrade, setQuickTrade] = useState<{ symbol: string; tradeType: TradeType } | null>(null);
  const [analysisSymbol, setAnalysisSymbol] = useState<string | null>(null);
  const [editingTrade, setEditingTrade] = useState<Trade | null>(null);
  const [busyTradeId, setBusyTradeId] = useState<number | null>(null);

  const pricedPositionsCount = summary.positions.filter((p) => p.has_price_data).length;
  const missingPriceDataCount = summary.positions.length - pricedPositionsCount;
  const priceCoveragePct = summary.positions.length > 0
    ? (pricedPositionsCount / summary.positions.length) * 100
    : 0;
  const latestPositionPriceDate = summary.positions
    .map((position) => position.price_as_of)
    .filter((value): value is string => Boolean(value))
    .sort()
    .at(-1) ?? null;

  async function handleFetchPriceHistory() {
    const missing = summary.positions.filter((p) => !p.has_price_data).map((p) => p.symbol);
    await runIngestion({ symbols: missing, only_missing: true });
    refetch();
    refetchSignals();
  }

  const accountLimit = entitlements?.account_limit ?? null;
  const atAccountLimit = accountLimit !== null && accounts.length >= accountLimit;

  async function handleCreateAccount(name: string, registrationType: RegistrationType, lotMethod: LotMethod) {
    const account = await createAccount({ name, registration_type: registrationType, lot_method: lotMethod });
    await refetchAccounts();
    return account;
  }

  async function handleTradeSubmit(values: TradeFormValues) {
    const trade = await submit(toCreateTradeInput(values));
    setQuickTrade(null);
    refetch();
    refetchTrades();
    refetchRealized();
    return trade;
  }

  async function handleUpdateTrade(input: UpdateTradeInput) {
    if (!editingTrade) return;
    await updateTrade(editingTrade.id, input);
    setEditingTrade(null);
    refetch();
    refetchTrades();
    refetchRealized();
    refetchSignals();
  }

  async function handleDeleteTrade(trade: Trade) {
    const label = `${trade.trade_type} ${trade.quantity} ${trade.instrument.symbol} @ ${trade.price}`;
    if (!window.confirm(`Delete this trade?\n\n${label}\n\nPositions and realised P&L will be recomputed from the remaining ledger.`)) {
      return;
    }
    setBusyTradeId(trade.id);
    try {
      await deleteTrade(trade.id);
      refetch();
      refetchTrades();
      refetchRealized();
      refetchSignals();
    } finally {
      setBusyTradeId(null);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-slate-900">Holdings</h1>
        {accountsLoading ? (
          <Spinner />
        ) : (
          <AccountSelector accounts={accounts} selectedId={resolvedAccountId} onChange={setAccountId} />
        )}
      </div>

      {accountsError && <ErrorBanner message={accountsError.message} />}
      {summaryError && <ErrorBanner message={summaryError.message} />}

      <Card title="Accounts">
        <p className="mb-1 text-sm text-slate-500">
          {accounts.length} of {accountLimit ?? "unlimited"} account{accountLimit === 1 ? "" : "s"} used.
        </p>
        <p className="mb-3 text-xs text-slate-400">
          The number in parentheses is the <code className="text-xs">account_id</code> to use for CSV import.
          {accountLimit === 1
            ? " Mini includes one portfolio book per workspace."
            : ""}
        </p>
        <AccountList
          accounts={accounts}
          selectedId={resolvedAccountId}
          onDeletedSelected={() => setAccountId(null)}
          onChanged={refetchAccounts}
        />
        {accounts.length > (accountLimit ?? Number.POSITIVE_INFINITY) && (
          <div className="mb-3 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900" role="status">
            This workspace has {accounts.length} accounts but the plan allows {accountLimit}. New accounts cannot be
            created. Keep one primary book and contact support if you need extras removed or an Enterprise limit.
          </div>
        )}
        {atAccountLimit ? (
          <p className="text-sm text-slate-400">
            {accountLimit === 1
              ? "Your plan includes one portfolio book — contact us if you need more (e.g. Enterprise)."
              : "Account limit reached for your plan — contact us to raise it."}
          </p>
        ) : (
          <CreateAccountForm onCreate={handleCreateAccount} />
        )}
      </Card>

      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
        <StatTile label="Invested Value" value={formatMoney(summary.invested_value)} />
        <StatTile label="Current Value" value={formatMoney(summary.current_value)} />
        <StatTile
          label="Unrealised P&L"
          value={`${formatSignedMoney(summary.unrealized_pnl)} (${formatSignedPct(summary.unrealized_pnl_pct)})`}
          valueClassName={pnlValueClass(summary.unrealized_pnl)}
        />
        <StatTile
          label="Day's P&L"
          value={`${formatSignedMoney(summary.day_pnl)} (${formatSignedPct(summary.day_pnl_pct)})`}
          valueClassName={pnlValueClass(summary.day_pnl)}
          hint="vs. most recent ingested close, not live intraday"
        />
        <StatTile
          label={`Realised P&L${realized ? ` · ${realized.year_label}` : ""}`}
          value={realized ? formatSignedMoney(realized.total) : "—"}
          valueClassName={realized ? pnlValueClass(realized.total) : undefined}
          hint={
            realized
              ? `${realized.short_term_label} ${formatSignedMoney(realized.short_term)} · ${realized.long_term_label} ${formatSignedMoney(realized.long_term)} (FIFO; details on Tax)`
              : undefined
          }
        />
      </div>

      <Card title="Market data coverage">
        <div className="grid gap-4 sm:grid-cols-3">
          <div className="rounded-xl border border-slate-200 bg-slate-50/80 p-3">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">Priced positions</p>
            <p className="mt-1 text-xl font-semibold tabular-nums text-slate-900">
              {pricedPositionsCount} <span className="text-sm font-medium text-slate-400">/ {summary.positions.length}</span>
            </p>
            <p className="mt-1 text-xs text-slate-500">Positions with available market prices</p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-slate-50/80 p-3">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">Coverage</p>
            <p className="mt-1 text-xl font-semibold tabular-nums text-slate-900">{priceCoveragePct.toFixed(0)}%</p>
            <div
              className="mt-2 h-1.5 overflow-hidden rounded-full bg-slate-200"
              role="progressbar"
              aria-label="Portfolio price coverage"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={Math.round(priceCoveragePct)}
            >
              <div className="h-full rounded-full bg-cyan-600 transition-all" style={{ width: `${priceCoveragePct}%` }} />
            </div>
            <p className="mt-1 text-xs text-slate-500">{missingPriceDataCount} without price data</p>
          </div>
          <div className="rounded-xl border border-slate-200 bg-slate-50/80 p-3">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">Latest position price</p>
            <p className="mt-1 text-lg font-semibold tabular-nums text-slate-900">
              {latestPositionPriceDate ? new Date(`${latestPositionPriceDate}T00:00:00`).toLocaleDateString() : "—"}
            </p>
            <p className="mt-1 text-xs text-slate-500">Latest reported position price date</p>
          </div>
        </div>
        <p className="mt-3 text-xs text-slate-500">
          Coverage reflects price availability, not intraday freshness. The portfolio summary is based on the latest ingested market data.
        </p>
      </Card>

      <Card title="Positions">
        {signals && (
          <p className="mb-2 text-xs text-slate-400">
            Hover a badge for the numbers behind it. {signals.disclaimer}
          </p>
        )}
        {summary.as_of && (
          <p className="mb-2 text-xs text-slate-400">Official EOD as-of {summary.as_of}</p>
        )}
        {missingPriceDataCount > 0 && (
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2">
            <p className="text-sm text-amber-800">
              {missingPriceDataCount} position{missingPriceDataCount === 1 ? "" : "s"} showing "No price data" —
              real price history hasn't been fetched for {missingPriceDataCount === 1 ? "it" : "them"} yet.
            </p>
            <Button variant="secondary" onClick={handleFetchPriceHistory} disabled={runningIngestion}>
              {runningIngestion ? "Fetching…" : "Fetch Price History"}
            </Button>
          </div>
        )}
        {ingestionError && <ErrorBanner message={ingestionError.message} />}
        {failedFetches.length > 0 && (
          <div className="mb-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800" role="status">
            <p className="font-medium">Couldn't fetch prices for {failedFetches.length} symbol(s):</p>
            <ul className="mt-1 list-disc pl-5">
              {failedFetches.map((r) => (
                <li key={r.symbol}>
                  {r.symbol} — {r.error} (tried {r.attempts}×)
                </li>
              ))}
            </ul>
          </div>
        )}
        {summaryLoading ? (
          <Spinner />
        ) : (
          <PositionsTable
            positions={summary.positions}
            onQuickTrade={(symbol, tradeType) => setQuickTrade({ symbol, tradeType })}
            accountId={resolvedAccountId}
            signals={signals?.positions ?? null}
          />
        )}
        {langGraph.research && summary.positions.length > 0 && (
          <div className="mt-3">
            <label className="text-sm text-slate-600">
              Analyze with LangGraph:{" "}
              <select
                className="ml-2 rounded border px-2 py-1 text-sm"
                value={analysisSymbol ?? ""}
                onChange={(e) => setAnalysisSymbol(e.target.value || null)}
              >
                <option value="">Select symbol…</option>
                {summary.positions.map((p) => (
                  <option key={p.symbol} value={p.symbol}>
                    {p.symbol}
                  </option>
                ))}
              </select>
            </label>
          </div>
        )}
      </Card>

      {langGraph.research && analysisSymbol && <HoldingsAnalysisCard symbol={analysisSymbol} accountId={resolvedAccountId} />}

      {market.features.research && <ResearchScoresCard accountId={resolvedAccountId} />}

      <Card title="Record a Trade">
        {resolvedAccountId ? (
          <TradeForm accountId={resolvedAccountId} onSubmit={handleTradeSubmit} />
        ) : (
          <p className="text-sm text-slate-400">Select an account above to record a trade.</p>
        )}
      </Card>

      <Card title="Transactions">
        {tradesLoading ? (
          <Spinner />
        ) : (
          <TransactionsTable
            trades={trades}
            accounts={accounts}
            onEdit={setEditingTrade}
            onDelete={handleDeleteTrade}
            busyTradeId={deleting ? busyTradeId : null}
          />
        )}
      </Card>

      <Card title="Bulk Import">
        <CsvUploadForm
          accounts={accounts}
          onUpload={async (file) => {
            const result = await upload(file);
            refetch();
            refetchRealized();
            refetchTrades();
            refetchAccounts();
            return result;
          }}
        />
      </Card>

      {quickTrade && (
        <Modal title={`${quickTrade.tradeType === "BUY" ? "Buy" : "Sell"} ${quickTrade.symbol}`} onClose={() => setQuickTrade(null)}>
          {resolvedAccountId ? (
            <TradeForm
              key={`${quickTrade.symbol}-${quickTrade.tradeType}`}
              accountId={resolvedAccountId}
              initialSymbol={quickTrade.symbol}
              initialTradeType={quickTrade.tradeType}
              onSubmit={handleTradeSubmit}
            />
          ) : (
            <p className="text-sm text-slate-400">Select an account above first, then try again.</p>
          )}
        </Modal>
      )}

      {editingTrade && (
        <Modal title={`Edit trade · ${editingTrade.instrument.symbol}`} onClose={() => setEditingTrade(null)}>
          <EditTradeForm
            key={editingTrade.id}
            trade={editingTrade}
            onSubmit={handleUpdateTrade}
            onCancel={() => setEditingTrade(null)}
          />
        </Modal>
      )}
    </div>
  );
}
