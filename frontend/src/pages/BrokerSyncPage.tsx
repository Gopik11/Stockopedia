import { useState } from "react";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { BrokerConnectForm } from "../components/broker/BrokerConnectForm";
import { SyncStatusLog } from "../components/broker/SyncStatusLog";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { useAccounts } from "../hooks/usePortfolio";
import { useBrokerConnect, useBrokerSync } from "../hooks/useBroker";
import type { BrokerCredentialsInput } from "../api/types";

export function BrokerSyncPage() {
  const { accounts } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const { data: connection, error: connectError, connect } = useBrokerConnect();
  const {
    positionsResult,
    tradesResult,
    loading,
    error: syncError,
    syncPositions,
    syncTrades,
  } = useBrokerSync();

  async function handleConnect(credentials: BrokerCredentialsInput) {
    if (!accountId) return;
    await connect(accountId, credentials);
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-slate-900">Broker Sync</h1>
        <AccountSelector accounts={accounts} selectedId={accountId} onChange={setAccountId} />
      </div>

      <Card title="Connect Broker">
        <p className="mb-3 text-sm text-slate-500">
          Uses Alpaca&apos;s API key/secret auth (paper or live).{" "}
          <strong className="text-slate-700">Credentials are encrypted before storage</strong> (Fernet
          symmetric encryption) and scoped to your account only — no other user can read or use them, and
          they're never returned in plaintext by any endpoint after this form submits.
        </p>
        {accountId ? (
          <BrokerConnectForm onConnect={handleConnect} />
        ) : (
          <p className="text-sm text-slate-400">Select an account above to connect a broker.</p>
        )}
        {connectError && <ErrorBanner message={connectError.message} />}
        {connection?.connected && (
          <p className="mt-3 text-sm text-green-600">Connected to {connection.base_url}.</p>
        )}
      </Card>

      <Card title="Sync">
        <div className="flex items-center gap-3">
          <Button onClick={() => accountId && syncPositions(accountId)} disabled={!accountId || loading}>
            {loading ? "Syncing…" : "Sync Positions"}
          </Button>
          <Button
            variant="secondary"
            onClick={() => accountId && syncTrades(accountId)}
            disabled={!accountId || loading}
          >
            {loading ? "Syncing…" : "Sync Trades"}
          </Button>
        </div>
        {syncError && <ErrorBanner message={syncError.message} />}
      </Card>

      <Card title="Sync Status &amp; Logs">
        <SyncStatusLog positionsResult={positionsResult} tradesResult={tradesResult} />
      </Card>
    </div>
  );
}
