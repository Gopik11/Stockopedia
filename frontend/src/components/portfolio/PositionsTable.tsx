import { Link } from "react-router-dom";
import type { PositionMarketData, PositionSignals } from "../../api/types";
import { PriceRangeCell, SignalBadges } from "./SignalBadges";
import { Table } from "../ui/Table";
import { formatMoney as formatMarketMoney, formatNumber } from "../../market/format";
import { isEtf } from "../../utils/assetType";

type PositionRow = PositionMarketData & { isin?: string | null };

interface PositionsTableProps {
  positions: PositionMarketData[];
  onQuickTrade?: (symbol: string, tradeType: "BUY" | "SELL") => void;
  accountId?: number | null;
  signals?: PositionSignals[] | null;
}

function formatMoney(value: number): string {
  return formatMarketMoney(value, { maximumFractionDigits: 2 });
}

function formatPct(value: number): string {
  return `${(value * 100).toFixed(2)}%`;
}

function pnlColor(value: number): string {
  if (value > 0) return "text-green-600";
  if (value < 0) return "text-red-600";
  return "text-slate-500";
}

function formatAsOf(dateStr: string | null): string {
  if (!dateStr) return "unknown date";
  return new Date(dateStr).toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

export function PositionsTable({ positions, onQuickTrade, accountId, signals }: PositionsTableProps) {
  const bySymbol = new Map((signals ?? []).map((s) => [s.symbol, s]));
  const rows = positions as PositionRow[];
  return (
    <Table
      rows={rows}
      rowKey={(position) => position.id}
      emptyMessage="No open positions yet."
      columns={[
        {
          key: "symbol",
          header: "Symbol",
          render: (p) => (
            <div className="flex flex-col gap-0.5">
              <div className="flex items-center gap-2">
                <Link
                  to={`/stock/${p.symbol}${accountId ? `?accountId=${accountId}` : ""}`}
                  className="font-medium text-brand-600 underline hover:text-brand-700"
                >
                  {p.symbol}
                </Link>
                {p.exchange && (
                  <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-slate-600">
                    {p.exchange}
                  </span>
                )}
                {isEtf(p.symbol) && (
                  <span className="rounded-full bg-indigo-100 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-indigo-700">
                    ETF
                  </span>
                )}
              </div>
              {p.isin && <span className="font-mono text-[10px] text-slate-400">{p.isin}</span>}
            </div>
          ),
        },
        { key: "name", header: "Name", render: (p) => p.name },
        { key: "sector", header: "Sector", render: (p) => p.sector || "—" },
        ...(signals
          ? [
              { key: "signals", header: "Signals", render: (p: PositionRow) => <SignalBadges signals={bySymbol.get(p.symbol)} /> },
              { key: "range", header: "Expected range (1d)", render: (p: PositionRow) => <PriceRangeCell signals={bySymbol.get(p.symbol)} /> },
            ]
          : []),
        { key: "quantity", header: "Qty", render: (p) => formatNumber(p.quantity) },
        { key: "avg_cost", header: "Avg Price", render: (p) => formatMoney(p.avg_cost) },
        {
          key: "ltp",
          header: "LTP",
          render: (p) =>
            p.has_price_data ? (
              <div>
                <div>{formatMoney(p.last_price!)}</div>
                <div
                  className="text-xs text-slate-400"
                  title={`End-of-day close as of ${p.price_as_of ?? "an earlier date"} — not a live intraday quote.`}
                >
                  EOD · {formatAsOf(p.price_as_of)}
                </div>
              </div>
            ) : (
              <span className="text-xs font-medium text-amber-600" title="No price history has been ingested yet for this symbol">
                No price data
              </span>
            ),
        },
        {
          key: "day_change",
          header: "Day Chg %",
          render: (p) =>
            p.day_change_pct !== null ? (
              <span className={pnlColor(p.day_change_pct)}>{formatPct(p.day_change_pct)}</span>
            ) : (
              "—"
            ),
        },
        { key: "invested_value", header: "Investment Value", render: (p) => formatMoney(p.invested_value) },
        { key: "current_value", header: "Current Value", render: (p) => formatMoney(p.current_value) },
        {
          key: "pnl",
          header: "P&L",
          render: (p) =>
            p.unrealized_pnl !== null ? (
              <span className={pnlColor(p.unrealized_pnl)}>
                {formatMoney(p.unrealized_pnl)} ({formatPct(p.unrealized_pnl_pct ?? 0)})
              </span>
            ) : (
              "—"
            ),
        },
        ...(onQuickTrade
          ? [
              {
                key: "action",
                header: "",
                render: (p: PositionRow) => (
                  <div className="flex gap-1.5">
                    <button
                      type="button"
                      onClick={() => onQuickTrade(p.symbol, "BUY")}
                      className="rounded-md bg-green-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-green-700"
                    >
                      Buy
                    </button>
                    <button
                      type="button"
                      onClick={() => onQuickTrade(p.symbol, "SELL")}
                      className="rounded-md bg-red-600 px-2.5 py-1 text-xs font-medium text-white hover:bg-red-700"
                    >
                      Sell
                    </button>
                  </div>
                ),
              },
            ]
          : []),
      ]}
    />
  );
}
