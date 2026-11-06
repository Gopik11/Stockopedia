import type { Account, Trade } from "../../api/types";
import { formatNumber } from "../../market/format";
import { Table } from "../ui/Table";

interface TransactionsTableProps {
  trades: Trade[];
  accounts: Account[];
}

/** Every recorded trade, newest first, with the details an import or the
 * trade form supplied (company, sector, exchange, broker, account). */
export function TransactionsTable({ trades, accounts }: TransactionsTableProps) {
  const accountName = new Map(accounts.map((account) => [account.id, account.name]));
  const rows = [...trades].sort((a, b) => b.trade_date.localeCompare(a.trade_date) || b.id - a.id);
  const dash = (value?: string | null) => value || "—";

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
        { key: "symbol", header: "Symbol", render: (t) => <span className="font-medium">{t.instrument.symbol}</span> },
        {
          key: "company",
          header: "Company",
          render: (t) => (t.instrument.name !== t.instrument.symbol ? t.instrument.name : "—"),
        },
        { key: "sector", header: "Sector", render: (t) => dash(t.instrument.sector) },
        { key: "qty", header: "Qty", render: (t) => formatNumber(t.quantity) },
        { key: "price", header: "Price", render: (t) => formatNumber(t.price, { maximumFractionDigits: 2 }) },
        { key: "exchange", header: "Exchange", render: (t) => dash(t.instrument.exchange) },
        { key: "broker", header: "Broker", render: (t) => dash(t.broker) },
        { key: "account", header: "Account", render: (t) => accountName.get(t.account_id) ?? `#${t.account_id}` },
      ]}
    />
  );
}
