import type { Account, Trade } from "../../api/types";
import { formatMoney, formatNumber } from "../../market/format";
import { Button } from "../ui/Button";
import { Table } from "../ui/Table";

interface TransactionsTableProps {
  trades: Trade[];
  accounts: Account[];
  onEdit?: (trade: Trade) => void;
  onDelete?: (trade: Trade) => void;
  busyTradeId?: number | null;
}

/** Every recorded trade, newest first, with the details an import or the
 * trade form supplied (company, sector, exchange, broker, account). */
export function TransactionsTable({
  trades,
  accounts,
  onEdit,
  onDelete,
  busyTradeId = null,
}: TransactionsTableProps) {
  const accountName = new Map(accounts.map((account) => [account.id, account.name]));
  const rows = [...trades].sort((a, b) => b.trade_date.localeCompare(a.trade_date) || b.id - a.id);
  const dash = (value?: string | null) => value || "—";
  const canAct = Boolean(onEdit || onDelete);

  return (
    <Table
      rows={rows}
      rowKey={(trade) => trade.id}
      emptyMessage="No transactions yet — record a trade or import a CSV."
      columns={[
        { key: "date", header: "Date", render: (t) => t.trade_date.slice(0, 10) },
        {
          key: "type",
          header: "Type",
          render: (t) => <span className={t.trade_type === "BUY" ? "text-green-700" : "text-red-700"}>{t.trade_type}</span>,
        },
        {
          key: "symbol",
          header: "Symbol",
          render: (t) => (
            <div className="flex flex-col">
              <span className="font-medium">{t.instrument.symbol}</span>
              {t.instrument.isin && <span className="font-mono text-[10px] text-slate-400">{t.instrument.isin}</span>}
            </div>
          ),
        },
        {
          key: "company",
          header: "Company",
          render: (t) => (t.instrument.name !== t.instrument.symbol ? t.instrument.name : "—"),
        },
        { key: "sector", header: "Sector", render: (t) => dash(t.instrument.sector) },
        { key: "qty", header: "Qty", render: (t) => formatNumber(t.quantity) },
        {
          key: "price",
          header: "Price",
          render: (t) => formatMoney(t.price, { maximumFractionDigits: 2 }),
        },
        { key: "exchange", header: "Exchange", render: (t) => dash(t.instrument.exchange) },
        { key: "broker", header: "Broker", render: (t) => dash(t.broker) },
        { key: "account", header: "Account", render: (t) => accountName.get(t.account_id) ?? `#${t.account_id}` },
        ...(canAct
          ? [
              {
                key: "actions",
                header: "Actions",
                render: (t: Trade) => {
                  const busy = busyTradeId === t.id;
                  return (
                    <div className="flex flex-wrap gap-2">
                      {onEdit && (
                        <Button
                          type="button"
                          variant="secondary"
                          className="!px-2 !py-1 text-xs"
                          disabled={busy}
                          onClick={() => onEdit(t)}
                        >
                          Edit
                        </Button>
                      )}
                      {onDelete && (
                        <Button
                          type="button"
                          variant="danger"
                          className="!px-2 !py-1 text-xs"
                          disabled={busy}
                          onClick={() => onDelete(t)}
                        >
                          {busy ? "…" : "Delete"}
                        </Button>
                      )}
                    </div>
                  );
                },
              },
            ]
          : []),
      ]}
    />
  );
}
