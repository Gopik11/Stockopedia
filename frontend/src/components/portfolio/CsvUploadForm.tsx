import { useRef, useState } from "react";
import type { Account, CsvIngestResult } from "../../api/types";
import { Button } from "../ui/Button";
import { getActiveMarket } from "../../market/format";

interface CsvUploadFormProps {
  onUpload: (file: File) => Promise<CsvIngestResult>;
  accounts?: Account[];
}

const TEMPLATE_COLUMNS = ["account_id", "symbol", "trade_type", "quantity", "price", "fee", "trade_date"] as const;

// India: a broker-style transactions layout. Account is a name (created if new).
const INDIA_TEMPLATE_COLUMNS = [
  "Transaction_Date", "Transaction_Type", "Stock_Symbol", "Company_Name", "Sector",
  "Quantity", "Price_INR", "Exchange", "Broker", "Account",
] as const;

function templateRows(accounts: Account[]): string[] {
  if (getActiveMarket().code === "IN") {
    const account = accounts[0]?.name ?? "Personal";
    return [
      INDIA_TEMPLATE_COLUMNS.join(","),
      ["15-03-2026", "BUY", "RELIANCE", "Reliance Industries Ltd", "Energy", "10", "1250.50", "NSE", "Zerodha", account].join(","),
      ["02-04-2026", "BUY", "TCS", "Tata Consultancy Services", "Information Technology", "4", "3400", "BSE", "Groww", account].join(","),
    ];
  }
  const exampleAccountId = accounts[0]?.id ?? "<your_account_id>";
  return [TEMPLATE_COLUMNS.join(","), [exampleAccountId, "AAPL", "BUY", "10", "150.25", "1.00", "2024-01-15"].join(",")];
}

function downloadTradesTemplate(accounts: Account[]) {
  const rows = templateRows(accounts);
  const blob = new Blob([rows.join("\n") + "\n"], { type: "text/csv" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "stocknova-trades-template.csv";
  link.click();
  URL.revokeObjectURL(url);
}

export function CsvUploadForm({ onUpload, accounts = [] }: CsvUploadFormProps) {
  const india = getActiveMarket().code === "IN";
  const inputRef = useRef<HTMLInputElement>(null);
  const [result, setResult] = useState<CsvIngestResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);

  async function handleUpload() {
    const file = inputRef.current?.files?.[0];
    if (!file) return;

    setUploading(true);
    setError(null);
    setResult(null);
    try {
      const outcome = await onUpload(file);
      setResult(outcome);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  return (
    <div className="space-y-3">
      <div>
        {india ? (
          <p className="text-sm text-slate-500">
            Columns: <code className="text-xs">{INDIA_TEMPLATE_COLUMNS.join(", ")}</code>. Company_Name, Sector,
            Exchange (NSE or BSE; NSE if blank) and Broker are optional. Dates as{" "}
            <code className="text-xs">DD-MM-YYYY</code>, <code className="text-xs">DD-Mon-YYYY</code> or{" "}
            <code className="text-xs">YYYY-MM-DD</code>; type <code className="text-xs">BUY</code>/
            <code className="text-xs">SELL</code>. Account is a name: a new name creates that account. Rows are
            recorded oldest first, whatever order the file is in.
          </p>
        ) : (
          <p className="text-sm text-slate-500">
            Columns: <code className="text-xs">{TEMPLATE_COLUMNS.join(", ")}</code> (fee is optional, defaults to 0).{" "}
            <code className="text-xs">trade_date</code> as <code className="text-xs">YYYY-MM-DD</code> or{" "}
            <code className="text-xs">M/D/YYYY</code> (e.g. Excel's default),{" "}
            <code className="text-xs">trade_type</code> is <code className="text-xs">BUY</code> or{" "}
            <code className="text-xs">SELL</code>. Optional extra columns: company_name, sector, exchange, broker,
            or an account name instead of account_id.
          </p>
        )}
        <button
          type="button"
          onClick={() => downloadTradesTemplate(accounts)}
          className="mt-1 text-sm font-medium text-brand-600 underline hover:text-brand-700"
        >
          Download a blank template
        </button>
      </div>
      <div className="flex items-center gap-3">
        <input ref={inputRef} type="file" accept=".csv" className="text-sm" />
        <Button onClick={handleUpload} disabled={uploading}>
          {uploading ? "Uploading…" : "Upload Trades CSV"}
        </Button>
      </div>
      {error && <p className="text-sm text-red-600">{error}</p>}
      {result && (
        <div className="text-sm text-slate-600">
          Processed {result.total_rows} row(s): {result.successful} succeeded, {result.failed} failed.
          {result.accounts_created && result.accounts_created.length > 0 && (
            <span> New account(s) created: {result.accounts_created.join(", ")}.</span>
          )}
          {result.errors.length > 0 && (
            <ul className="mt-2 list-disc pl-5 text-red-600">
              {result.errors.map((e) => (
                <li key={e.row_number}>
                  Row {e.row_number}: {e.error}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
