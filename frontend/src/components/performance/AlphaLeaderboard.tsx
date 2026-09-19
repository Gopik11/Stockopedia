import type { AlphaScoreEntry } from "../../api/types";
import { Table } from "../ui/Table";
import { TierBadge } from "./TierBadge";

function formatAlpha(value: number | null): string {
  return value !== null ? value.toFixed(3) : "—";
}

export function AlphaLeaderboard({ rankings }: { rankings: AlphaScoreEntry[] }) {
  return (
    <Table
      rows={rankings}
      rowKey={(row) => row.asset}
      emptyMessage="No evaluated signals yet — run the evaluation pipeline first."
      columns={[
        { key: "asset", header: "Asset", render: (row) => <span className="font-medium">{row.asset}</span> },
        { key: "tier", header: "Tier", render: (row) => <TierBadge tier={row.tier} /> },
        { key: "alpha_1d", header: "Alpha (1d)", render: (row) => formatAlpha(row.alpha_1d) },
        { key: "alpha_3d", header: "Alpha (3d)", render: (row) => formatAlpha(row.alpha_3d) },
        { key: "alpha_7d", header: "Alpha (7d)", render: (row) => formatAlpha(row.alpha_7d) },
        {
          key: "alpha_trend",
          header: "Trend",
          render: (row) =>
            row.alpha_trend === null ? (
              "—"
            ) : (
              <span className={row.alpha_trend >= 0 ? "text-green-600" : "text-red-600"}>
                {row.alpha_trend >= 0 ? "▲" : "▼"} {Math.abs(row.alpha_trend).toFixed(3)}
              </span>
            ),
        },
        { key: "sample_size", header: "Sample", render: (row) => row.sample_size },
      ]}
    />
  );
}
