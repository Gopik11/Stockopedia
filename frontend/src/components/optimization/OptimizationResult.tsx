import type { OptimizationResponse } from "../../api/types";
import { StatTile } from "../ui/StatTile";
import { Table } from "../ui/Table";

export function OptimizationResult({ result }: { result: OptimizationResponse | null }) {
  if (!result) {
    return <p className="text-sm text-slate-400">Run the optimizer to see suggested target weights.</p>;
  }

  const rows = Object.entries(result.weights)
    .map(([symbol, weight]) => ({ symbol, weight }))
    .sort((a, b) => b.weight - a.weight);

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <StatTile label="Expected Return" value={`${(result.expected_return * 100).toFixed(2)}%`} />
        <StatTile label="Expected Volatility" value={`${(result.expected_volatility * 100).toFixed(2)}%`} />
        <StatTile label="Sharpe Ratio" value={result.sharpe_ratio.toFixed(2)} />
      </div>
      <Table
        rows={rows}
        rowKey={(row) => row.symbol}
        columns={[
          { key: "symbol", header: "Symbol", render: (row) => row.symbol },
          { key: "weight", header: "Target Weight", render: (row) => `${(row.weight * 100).toFixed(1)}%` },
        ]}
      />
    </div>
  );
}
