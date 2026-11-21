import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { StatTile } from "../components/ui/StatTile";
import { Table } from "../components/ui/Table";
import { useLiveData } from "../hooks/useLiveData";

export function DataValidationPage() {
  const { tickers, loading, runningIngestion, error, runIngestion } = useLiveData();

  const totalRows = tickers.reduce((sum, ticker) => sum + ticker.row_count, 0);
  const invalidCount = tickers.filter((ticker) => !ticker.is_valid).length;
  const totalMissingDays = tickers.reduce((sum, ticker) => sum + ticker.missing_day_count, 0);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">Data Validation</h1>
        <Button onClick={() => runIngestion()} disabled={runningIngestion}>
          {runningIngestion ? "Running Ingestion…" : "Run Ingestion"}
        </Button>
      </div>

      <p className="text-sm text-slate-500">
        Real daily OHLCV data from Yahoo Finance, stored as shared market reference data — not scoped to any one
        portfolio. "Run Ingestion" with no changes covers a small curated list of common tickers plus every symbol
        your own workspace currently holds, so a real holding is never permanently stuck without price history.
        See the backend README's Phase 0 section for how to run this from the command line instead.
      </p>

      {error && <ErrorBanner message={error.message} />}
      {loading && tickers.length === 0 && <p className="text-sm text-slate-400">Loading ingestion status…</p>}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <StatTile label="Total Rows Ingested" value={String(totalRows)} />
        <StatTile label="Tickers With Issues" value={String(invalidCount)} />
        <StatTile label="Total Missing Days" value={String(totalMissingDays)} />
      </div>

      <Card title="Ingestion Status Per Ticker">
        <Table
          rows={tickers}
          rowKey={(row) => row.symbol}
          emptyMessage="No status yet."
          columns={[
            { key: "symbol", header: "Symbol", render: (row) => <span className="font-medium">{row.symbol}</span> },
            { key: "row_count", header: "Rows", render: (row) => row.row_count },
            { key: "earliest_date", header: "Earliest Date", render: (row) => row.earliest_date ?? "—" },
            { key: "latest_date", header: "Latest Date", render: (row) => row.latest_date ?? "—" },
            { key: "missing_day_count", header: "Missing Days", render: (row) => row.missing_day_count },
            {
              key: "is_valid",
              header: "Status",
              render: (row) => (
                <span className={row.is_valid ? "text-green-600" : "text-red-600"}>
                  {row.is_valid ? "Valid" : "Issues Found"}
                </span>
              ),
            },
          ]}
        />
      </Card>

      <Card title="Validation Errors">
        {tickers.some((ticker) => ticker.errors.length > 0) ? (
          <div className="space-y-3">
            {tickers
              .filter((ticker) => ticker.errors.length > 0)
              .map((ticker) => (
                <div key={ticker.symbol}>
                  <p className="text-sm font-medium text-slate-700">{ticker.symbol}</p>
                  <ul className="list-disc space-y-1 pl-5 text-sm text-red-600">
                    {ticker.errors.map((err, i) => (
                      <li key={i}>{err}</li>
                    ))}
                  </ul>
                </div>
              ))}
          </div>
        ) : (
          <p className="text-sm text-slate-400">No validation errors across any ticker.</p>
        )}
      </Card>

      <Card title="Missing Days Detail">
        {tickers.some((ticker) => ticker.missing_day_count > 0) ? (
          <div className="space-y-3">
            {tickers
              .filter((ticker) => ticker.missing_day_count > 0)
              .map((ticker) => (
                <div key={ticker.symbol}>
                  <p className="text-sm font-medium text-slate-700">
                    {ticker.symbol} ({ticker.missing_day_count})
                  </p>
                  <p className="text-xs text-slate-500">{ticker.missing_days.slice(0, 15).join(", ")}</p>
                </div>
              ))}
          </div>
        ) : (
          <p className="text-sm text-slate-400">No missing trading days detected.</p>
        )}
      </Card>
    </div>
  );
}
