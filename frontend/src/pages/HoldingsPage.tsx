import { useMemo, useState } from "react";
import { useAuth } from "../auth/useAuth";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { CreateAccountForm } from "../components/portfolio/CreateAccountForm";
import { PositionsTable } from "../components/portfolio/PositionsTable";
import { TradeForm, toCreateTradeInput, type TradeFormValues } from "../components/portfolio/TradeForm";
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
  usePortfolioSignals,
  usePositionsSummary,
  useTrades,
} from "../hooks/usePortfolio";
import { TransactionsTable } from "../components/portfolio/TransactionsTable";
import { useLiveData } from "../hooks/useLiveData";
import type { LotMethod, RegistrationType, TradeType } from "../api/types";
import { formatNumber } from "../market/format";
import { useMarket } from "../market/MarketProvider";
import { useRealizedSummary } from "../hooks/useTax";
import { useLangGraphAccess } from "../hooks/useLangGraphAccess";

function formatMoney(value: number): string {
  return formatNumber(value, { maximumFractionDigits: 2 });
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

  const accountLimit = entitlements?.account_limit ?? null;
  const singleAccountPlan = accountLimit === 1;
  const atAccountLimit = accountLimit !== null && accounts.length >= accountLimit;

  const primaryAccount = useMemo(() => {
    if (accounts.length === 0) return null;
    return accounts.slice().sort((a, b) => a.id - b.id)[0];
  }, [accounts]);

  // Mini always works on the primary book; Enterprise keeps free selection.
  const effectiveAccountId = singleAccountPlan
    ? (primaryAccount?.id ?? null)
    : accountId;

  const displayAccounts = singleAccountPlan && primaryAccount ? [primaryAccount] : accounts;

  const {
    summary,
    loading: summaryLoading,
    error: summaryError,
    refetch,
  } = usePositionsSummary(effectiveAccountId ?? undefined);
  const { submit } = useCreateTrade();
  const { submit: createAccount } = useCreateAccount();
  const { upload } = useCsvIngest();
  const { trades, loading: tradesLoading, refetch: refetchTrades } = useTrades(effectiveAccountId ?? undefined);
  const { signals, refetch: refetchSignals } = usePortfolioSignals(effectiveAccountId ?? undefined);
  const { runningIngestion, error: ingestionError, runIngestion, results: ingestResults } = useLiveData();
  const { summary: realized, refetch: refetchRealized } = useRealizedSummary(
    undefined,
    effectiveAccountId ?? undefined,
  );
  const failedFetches = (ingestResults ?? []).filter((r) => r.error);
  const [quickTrade, setQuickTrade] = useState<{ symbol: string; tradeType: TradeType } | null>(null);
  const [analysisSymbol, setAnalysisSymbol] = useState<string | null>(null);

  const missingPriceDataCount = summary.positions.filter((p) => !p.has_price_data).length;

  async function handleFetchPriceHistory() {
    const missing = summary.positions.filter((p) => !p.has_price_data).map((p) => p.symbol);
    await runIngestion({ symbols: missing, only_missing: true });
    refetch();
    refetchSignals();
  }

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

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-slate-900">Holdings</h1>
        {accountsLoading ? (
          <Spinner />
        ) : (
          <AccountSelector
            accounts={accounts}
            selectedId={effectiveAccountId}
            onChange={setAccountId}
            singleAccount={singleAccountPlan}
          />
        )}
      </div>

      {accountsError && <ErrorBanner message={accountsError.message} />}
      {summaryError && <ErrorBanner message={summaryError.message} />}

      <Card title="Accounts">
        {singleAccountPlan ? (
          <>
            <p className="mb-3 text-sm text-slate-600">
              Mini includes one portfolio book. Use this book for trades and CSV import
              {primaryAccount ? (
                <>
                  {" "}
                  (<code className="text-xs">account_id={primaryAccount.id}</code>).
                </>
              ) : (
                "."
              )}
            </p>
            {primaryAccount && (
              <p className="mb-3 text-sm text-slate-800">
                {primaryAccount.name} <span className="text-slate-400">(#{primaryAccount.id})</span>
              </p>
            )}
            {accounts.length > 1 && (
              <p className="mb-3 text-xs text-amber-800">
                Extra books from an earlier plan are hidden here. Support can remove unused ones from the
                database if needed.
              </p>
            )}
            {!primaryAccount && !accountsLoading && (
              <CreateAccountForm onCreate={handleCreateAccount} />
            )}
            {primaryAccount && (
              <p className="text-sm text-slate-400">
                Your plan includes one portfolio book — contact us if you need more (e.g. Enterprise).
              </p>
            )}
          </>
        ) : (
          <>
            <p className="mb-1 text-sm text-slate-500">
              {accounts.length} of {accountLimit ?? "unlimited"} account{accountLimit === 1 ? "" : "s"} used.
            </p>
            <p className="mb-3 text-xs text-slate-400">
              The number in parentheses is the <code className="text-xs">account_id</code> to use for CSV import.
            </p>
            <ul className="mb-4 space-y-1 text-sm text-slate-700">
              {accounts.map((account) => (
                <li key={account.id}>
                  {account.name} <span className="text-slate-400">(#{account.id})</span>
                </li>
              ))}
            </ul>
            {atAccountLimit ? (
              <p className="text-sm text-slate-400">Account limit reached for your plan — contact us to raise it.</p>
            ) : (
              <CreateAccountForm onCreate={handleCreateAccount} />
            )}
          </>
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
            accountId={effectiveAccountId}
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

      {langGraph.research && analysisSymbol && (
        <HoldingsAnalysisCard symbol={analysisSymbol} accountId={effectiveAccountId} />
      )}

      {market.features.research && <ResearchScoresCard accountId={effectiveAccountId} />}

      <Card title="Record a Trade">
        {effectiveAccountId ? (
          <TradeForm accountId={effectiveAccountId} onSubmit={handleTradeSubmit} />
        ) : (
          <p className="text-sm text-slate-400">Create a portfolio book to record a trade.</p>
        )}
      </Card>

      <Card title="Transactions">
        {tradesLoading ? <Spinner /> : <TransactionsTable trades={trades} accounts={displayAccounts} />}
      </Card>

      <Card title="Bulk Import">
        <CsvUploadForm
          accounts={displayAccounts}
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
        <Modal
          title={`${quickTrade.tradeType === "BUY" ? "Buy" : "Sell"} ${quickTrade.symbol}`}
          onClose={() => setQuickTrade(null)}
        >
          {effectiveAccountId ? (
            <TradeForm
              key={`${quickTrade.symbol}-${quickTrade.tradeType}`}
              accountId={effectiveAccountId}
              initialSymbol={quickTrade.symbol}
              initialTradeType={quickTrade.tradeType}
              onSubmit={handleTradeSubmit}
            />
          ) : (
            <p className="text-sm text-slate-400">Create a portfolio book first, then try again.</p>
          )}
        </Modal>
      )}
    </div>
  );
}
