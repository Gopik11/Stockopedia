import { useRef, useState } from "react";
import type { Account, CsvIngestResult } from "../../api/types";
import { Button } from "../ui/Button";

interface CsvUploadFormProps {
  onUpload: (file: File) => Promise<CsvIngestResult>;
  accounts?: Account[];
}

const TEMPLATE_COLUMNS = ["account_id", "symbol", "trade_type", "quantity", "price", "fee", "trade_date"] as const;

function downloadTradesTemplate(accounts: Account[]) {
  const exampleAccountId = accounts[0]?.id ?? "<your_account_id>";
  const rows = [
    TEMPLATE_COLUMNS.join(","),
    [exampleAccountId, "AAPL", "BUY", "10", "150.25", "1.00", "2024-01-15"].join(","),
  ];
  const blob = new Blob([rows.join("\n") + "\n"], { type: "text/csv" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "stocknova-trades-template.csv";
  link.click();
  URL.revokeObjectURL(url);
}

export function CsvUploadForm({ onUpload, accounts = [] }: CsvUploadFormProps) {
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
        <p className="text-sm text-slate-500">
          Columns: <code className="text-xs">{TEMPLATE_COLUMNS.join(", ")}</code> (fee is optional, defaults to 0).{" "}
          <code className="text-xs">trade_date</code> as <code className="text-xs">YYYY-MM-DD</code> or{" "}
          <code className="text-xs">M/D/YYYY</code> (e.g. Excel's default),{" "}
          <code className="text-xs">trade_type</code> is <code className="text-xs">BUY</code> or{" "}
          <code className="text-xs">SELL</code>.
        </p>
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
