import type { InstrumentFactorBetas } from "../../api/types";
import { HoverValue } from "../ui/HoverValue";
import { Table, type Column } from "../ui/Table";

export function FactorTable({ instrumentBetas }: { instrumentBetas: InstrumentFactorBetas[] }) {
  const factorNames = Array.from(
    new Set(instrumentBetas.flatMap((item) => Object.keys(item.betas).filter((key) => key !== "alpha"))),
  );

  const columns: Column<InstrumentFactorBetas>[] = [
    { key: "symbol", header: "Symbol", render: (row) => row.symbol },
    {
      key: "alpha",
      header: "Alpha",
      render: (row) => (
        <HoverValue
          display={(row.betas.alpha ?? 0).toFixed(4)}
          tooltipTitle={`${row.symbol} — Alpha`}
          tooltipValue={(row.betas.alpha ?? 0).toFixed(6)}
        />
      ),
    },
    ...factorNames.map((factor) => ({
      key: factor,
      header: factor,
      render: (row: InstrumentFactorBetas) => (
        <HoverValue
          display={(row.betas[factor] ?? 0).toFixed(2)}
          tooltipTitle={`${row.symbol} — ${factor} beta`}
          tooltipValue={(row.betas[factor] ?? 0).toFixed(4)}
        />
      ),
    })),
  ];

  return (
    <Table
      rows={instrumentBetas}
      rowKey={(row) => row.symbol}
      emptyMessage="Compute factor exposures to see instrument betas."
      columns={columns}
    />
  );
}
