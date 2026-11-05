import { useState } from "react";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { Table } from "../components/ui/Table";
import { useDownloadRealizedCsv, useRealizedGains, useRecomputeTax, useWashCandidates } from "../hooks/useTax";
import type { RealizedGain } from "../api/types";
import { StatTile } from "../components/ui/StatTile";
import { fiscalYearLabel, formatNumber } from "../market/format";
import { useMarket } from "../market/MarketProvider";

function formatMoney(value: number): string {
  return formatNumber(value, { maximumFractionDigits: 2 });
}

function gainClass(value: number): string {
  if (value > 0) return "text-green-600";
  if (value < 0) return "text-red-600";
  return "text-slate-700";
}

/** The tax year containing today, as the year it starts in: the calendar
 * year in the US, the April–March financial year in India. */
function currentTaxYear(startMonth: number): number {
  const now = new Date();
  return now.getMonth() + 1 >= startMonth ? now.getFullYear() : now.getFullYear() - 1;
}

export function TaxPage() {
  const market = useMarket();
  // India (Phase 0): STCG/LTCG on the April–March year, no wash-sale rule.
  const india = market.tax_regime === "IN";
  const startMonth = market.fiscal_year_start_month;
  const thisYear = currentTaxYear(startMonth);
  const yearOptions = [thisYear, thisYear - 1, thisYear - 2, thisYear - 3];
  const yearLabel = (y: number) => fiscalYearLabel(new Date(y, startMonth - 1, 1));
  const [year, setYear] = useState(thisYear);
  const { realized, loading: realizedLoading, error: realizedError, refetch: refetchRealized } = useRealizedGains(year);
  const { candidates, loading: candidatesLoading, error: candidatesError, refetch: refetchCandidates } = useWashCandidates(year);
  const { download, downloading, error: downloadError } = useDownloadRealizedCsv();
  const { submit: recompute, submitting: recomputing, error: recomputeError } = useRecomputeTax();

  async function handleRecompute() {
    await recompute();
    refetchRealized();
    refetchCandidates();
  }

  const usColumns = [
    { key: "symbol", header: "Symbol", render: (row: RealizedGain) => <span className="font-medium">{row.symbol}</span> },
    { key: "account", header: "Account", render: (row: RealizedGain) => `${row.account_name} (${row.registration_type})` },
    { key: "qty", header: "Qty", render: (row: RealizedGain) => row.qty },
    { key: "acquired", header: "Acquired", render: (row: RealizedGain) => row.date_acquired },
    { key: "sold", header: "Sold", render: (row: RealizedGain) => row.date_sold },
    { key: "proceeds", header: "Proceeds", render: (row: RealizedGain) => formatMoney(row.proceeds) },
    { key: "cost_basis", header: "Cost Basis", render: (row: RealizedGain) => formatMoney(row.cost_basis) },
    {
      key: "gain_loss",
      header: "Gain/Loss",
      render: (row: RealizedGain) => <span className={gainClass(row.gain_loss)}>{formatMoney(row.gain_loss)}</span>,
    },
    { key: "term", header: "Term", render: (row: RealizedGain) => row.st_or_lt },
    {
      key: "wash",
      header: "Wash",
      render: (row: RealizedGain) =>
        row.wash_candidate ? (
          <span className="text-amber-700">
            Candidate{row.ira_trap ? " · IRA" : ""}
            {row.wash_disallowed_estimate !== null ? ` (~${formatMoney(row.wash_disallowed_estimate)})` : ""}
          </span>
        ) : (
          "—"
        ),
    },
  ];
  const termLabel = (row: RealizedGain) => (row.st_or_lt === "LT" ? "LTCG" : "STCG");
  // India: no IRA registration types, no wash-sale column; terms as STCG/LTCG.
  const indiaColumns = usColumns
    .filter((column) => column.key !== "wash")
    .map((column) => {
      if (column.key === "account") return { ...column, render: (row: RealizedGain) => row.account_name };
      if (column.key === "term") return { ...column, render: termLabel };
      return column;
    });
  const columns = india ? indiaColumns : usColumns;
  const totalFor = (term: string) =>
    realized.filter((row) => row.st_or_lt === term).reduce((sum, row) => sum + row.gain_loss, 0);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">Tax</h1>
        <div className="flex items-center gap-2">
          <select
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            value={year}
            onChange={(e) => setYear(Number(e.target.value))}
          >
            {yearOptions.map((y) => (
              <option key={y} value={y}>
                {yearLabel(y)}
              </option>
            ))}
          </select>
          <Button variant="secondary" onClick={() => download(year)} disabled={downloading}>
            {downloading ? "Downloading…" : "Download CSV"}
          </Button>
          <Button variant="secondary" onClick={handleRecompute} disabled={recomputing}>
            {recomputing ? "Recomputing…" : "Recompute"}
          </Button>
        </div>
      </div>

      {india ? (
        <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800" role="status">
          Indicative capital gains on listed shares for your records and your CA — not a tax computation or filing.
          FIFO cost basis; long-term (LTCG) means held for more than 12 months. Tax amounts, the LTCG exemption,
          grandfathering for pre-2018 holdings and Schedule 112A arrive in a later release.
        </div>
      ) : (
        <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800" role="status">
          Candidate flags for your CPA. Not a determination under IRC Section 1091. Not a Form 1099-B — your broker's
          own tax documents govern. FIFO cost basis only; specific-lot selection isn't implemented yet.
        </div>
      )}

      {india && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          {(["ST", "LT"] as const).map((term) => (
            <StatTile
              key={term}
              label={`${term}CG — ${yearLabel(year)}`}
              value={formatMoney(totalFor(term))}
              valueClassName={gainClass(totalFor(term))}
            />
          ))}
        </div>
      )}

      {realizedError && <ErrorBanner message={realizedError.message} />}
      {candidatesError && <ErrorBanner message={candidatesError.message} />}
      {downloadError && <ErrorBanner message={downloadError.message} />}
      {recomputeError && <ErrorBanner message={recomputeError.message} />}

      {!india && candidates.length > 0 && (
        <Card title={`Wash-Sale Candidates (${candidates.length})`}>
          {candidates.some((c) => c.ira_trap) && (
            <p className="mb-3 text-sm text-amber-800">
              One or more candidates involve an IRA or 401(k) replacement purchase: the loss may be permanently
              disallowed, since IRA basis typically isn't increased (Pub 550 / Rev. Rul. 2008-5). Not advice.
            </p>
          )}
          {candidatesLoading ? (
            <p className="py-6 text-center text-sm text-slate-400">Loading…</p>
          ) : (
            <Table rows={candidates} rowKey={(row) => row.lot_close_id} columns={columns} />
          )}
        </Card>
      )}

      <Card title={`Realized Gains — ${yearLabel(year)}`}>
        {realizedLoading ? (
          <p className="py-6 text-center text-sm text-slate-400">Loading…</p>
        ) : (
          <Table
            rows={realized}
            rowKey={(row) => row.lot_close_id}
            columns={columns}
            emptyMessage="No realized gains or losses for this year yet."
          />
        )}
      </Card>
    </div>
  );
}
