import { useMemo, useState } from "react";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { Card } from "../components/ui/Card";
import { StatTile } from "../components/ui/StatTile";
import { Spinner } from "../components/ui/Spinner";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { Table } from "../components/ui/Table";
import { useAccounts, usePositions } from "../hooks/usePortfolio";

export function ScenarioSimulatorPage() {
  const { accounts } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const { positions, loading, error } = usePositions(accountId ?? undefined);
  const [shockPercent, setShockPercent] = useState(-10);

  const scenario = useMemo(() => {
    const rows = positions.map((position) => {
      const baseValue = position.quantity * position.avg_cost;
      const shockedValue = baseValue * (1 + shockPercent / 100);
      return {
        symbol: position.instrument.symbol,
        baseValue,
        shockedValue,
        change: shockedValue - baseValue,
      };
    });
    const baseTotal = rows.reduce((sum, r) => sum + r.baseValue, 0);
    const shockedTotal = rows.reduce((sum, r) => sum + r.shockedValue, 0);
    return { rows, baseTotal, shockedTotal };
  }, [positions, shockPercent]);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-slate-900">Scenario Simulator</h1>
        <AccountSelector accounts={accounts} selectedId={accountId} onChange={setAccountId} />
      </div>

      <Card title="Market Shock">
        <p className="mb-2 text-sm text-slate-500">
          Apply a uniform price shock across all held positions to estimate the portfolio impact. This
          runs entirely client-side today; wire it to a dedicated backend scenario endpoint once one
          exists.
        </p>
        <input
          type="range"
          min={-50}
          max={50}
          value={shockPercent}
          onChange={(e) => setShockPercent(Number(e.target.value))}
          className="w-full"
        />
        <p className="text-sm font-medium text-slate-700">{shockPercent}% shock</p>
      </Card>

      {error && <ErrorBanner message={error.message} />}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <StatTile
          label="Current Value"
          value={scenario.baseTotal.toLocaleString(undefined, { maximumFractionDigits: 2 })}
        />
        <StatTile
          label="Shocked Value"
          value={scenario.shockedTotal.toLocaleString(undefined, { maximumFractionDigits: 2 })}
        />
        <StatTile
          label="Estimated Impact"
          value={(scenario.shockedTotal - scenario.baseTotal).toLocaleString(undefined, {
            maximumFractionDigits: 2,
          })}
        />
      </div>

      <Card title="Per-Position Impact">
        {loading ? (
          <Spinner />
        ) : (
          <Table
            rows={scenario.rows}
            rowKey={(row) => row.symbol}
            columns={[
              { key: "symbol", header: "Symbol", render: (r) => r.symbol },
              { key: "base", header: "Current Value", render: (r) => r.baseValue.toFixed(2) },
              { key: "shocked", header: "Shocked Value", render: (r) => r.shockedValue.toFixed(2) },
              { key: "change", header: "Change", render: (r) => r.change.toFixed(2) },
            ]}
          />
        )}
      </Card>
    </div>
  );
}
