import { useEffect, useState } from "react";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { HealthScoreCard } from "../components/alerts/HealthScoreCard";
import { AlertsList } from "../components/alerts/AlertsList";
import { useAccounts, usePositions } from "../hooks/usePortfolio";
import { useHealthCheck, useRunAlertNotifications } from "../hooks/useAlerts";

export function AlertsHealthPage() {
  const { accounts } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const resolvedAccountId = accountId ?? accounts[0]?.id ?? null;
  useEffect(() => {
    if (accountId === null && accounts.length > 0) setAccountId(accounts[0].id);
  }, [accounts, accountId]);
  const { positions } = usePositions(resolvedAccountId ?? undefined);
  const { data, loading, error, check } = useHealthCheck();
  const { data: notificationsData, loading: notificationsLoading, error: notificationsError, runNow } =
    useRunAlertNotifications();

  async function handleCheck() {
    const totalValue = positions.reduce((sum, p) => sum + p.quantity * p.avg_cost, 0);
    const weights = Object.fromEntries(
      positions.map((p) => [p.instrument.symbol, totalValue > 0 ? (p.quantity * p.avg_cost) / totalValue : 0]),
    );
    await check({ weights });
  }

  const insufficientHint =
    data?.alerts?.find((a) => a.type === "insufficient_data")?.message ??
    (positions.length === 0 && data?.health_score == null
      ? "Not enough data to score portfolio health — record holdings first."
      : null);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-slate-900">Alerts & Health</h1>
        <AccountSelector accounts={accounts} selectedId={resolvedAccountId} onChange={setAccountId} />
      </div>

      <Card title="Run Health Check">
        <p className="mb-3 text-sm text-slate-500">
          Uses the selected account's current position weights to check for concentration risk.
          Drawdown, correlation-spike, and factor-drift checks accept additional inputs from the Analytics
          and Factor Model pages via the same underlying endpoint. An empty book scores as "not enough
          data", not a perfect 100.
        </p>
        <Button onClick={handleCheck} disabled={!resolvedAccountId || loading}>
          {loading ? "Checking…" : "Run Health Check"}
        </Button>
        {error && <ErrorBanner message={error.message} />}
      </Card>

      <HealthScoreCard score={data?.health_score ?? null} hint={insufficientHint} />

      <Card title="Active Alerts">
        <AlertsList alerts={data?.alerts ?? []} />
      </Card>

      <Card title="Real Alert Delivery">
        <p className="mb-3 text-sm text-slate-500">
          Checks concentration, drawdown, and correlation-spike conditions across all of your accounts using
          their real current holdings and ingested price history — the same check the scheduled background
          job runs, available on demand. Use this to check right now instead of waiting.
        </p>
        <Button onClick={() => runNow()} disabled={notificationsLoading}>
          {notificationsLoading ? "Checking…" : "Check & Email Real Alerts Now"}
        </Button>
        {notificationsError && <ErrorBanner message={notificationsError.message} />}
        {notificationsData && (
          <div className="mt-3">
            {notificationsData.new_alerts.length === 0 ? (
              <p className="text-sm text-slate-400">No new alerts across your accounts.</p>
            ) : (
              <>
                <p className="mb-2 text-sm text-slate-600">
                  {notificationsData.new_alerts.length} new alert(s) found — an email was sent if delivery is
                  configured on the server:
                </p>
                <AlertsList alerts={notificationsData.new_alerts} />
              </>
            )}
          </div>
        )}
      </Card>
    </div>
  );
}
