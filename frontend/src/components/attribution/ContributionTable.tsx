import { Table } from "../ui/Table";

interface ContributionRow {
  symbol: string;
  contribution: number;
}

export function ContributionTable({ contributions }: { contributions: Record<string, number> }) {
  const rows: ContributionRow[] = Object.entries(contributions)
    .map(([symbol, contribution]) => ({ symbol, contribution }))
    .sort((a, b) => b.contribution - a.contribution);

  return (
    <Table
      rows={rows}
      rowKey={(row) => row.symbol}
      emptyMessage="Run attribution to see position contributions."
      columns={[
        { key: "symbol", header: "Symbol", render: (row) => row.symbol },
        {
          key: "contribution",
          header: "Contribution",
          render: (row) => `${(row.contribution * 100).toFixed(2)}%`,
        },
      ]}
    />
  );
}
