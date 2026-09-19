import { useState } from "react";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { HealthScoreCard } from "../components/alerts/HealthScoreCard";
import { AlertsList } from "../components/alerts/AlertsList";
import { useAccounts, usePositions } from "../hooks/usePortfolio";
import { useHealthCheck } from "../hooks/useAlerts";

export function AlertsHealthPage() {
  const { accounts } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const { positions } = usePositions(accountId ?? undefined);
  const { data, loading, error, check } = useHealthCheck();

  async function handleCheck() {
    const totalValue = positions.reduce((sum, p) => sum + p.quantity * p.avg_cost, 0);
    const weights = Object.fromEntries(
      positions.map((p) => [p.instrument.symbol, totalValue > 0 ? (p.quantity * p.avg_cost) / totalValue : 0]),
    );
    await check({ weights });
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-slate-900">Alerts &amp; Health</h1>
        <AccountSelector accounts={accounts} selectedId={accountId} onChange={setAccountId} />
      </div>

      <Card title="Run Health Check">
        <p className="mb-3 text-sm text-slate-500">
          Uses the selected account&apos;s current position weights to check for concentration risk.
          Drawdown, correlation-spike, and factor-drift checks accept additional inputs from the Analytics
          and Factor Model pages via the same underlying endpoint.
        </p>
        <Button onClick={handleCheck} disabled={!accountId || loading}>
          {loading ? "Checking…" : "Run Health Check"}
        </Button>
        {error && <ErrorBanner message={error.message} />}
      </Card>

      <HealthScoreCard score={data?.health_score ?? null} />

      <Card title="Active Alerts">
        <AlertsList alerts={data?.alerts ?? []} />
      </Card>
    </div>
  );
}
