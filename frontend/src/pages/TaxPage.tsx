import { useState } from "react";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { Table } from "../components/ui/Table";
import {
  useDownloadRealizedCsv,
  useDownloadSchedule112aCsv,
  useHarvestCandidates,
  useRealizedGains,
  useRealizedSummary,
  useRecomputeTax,
  useWashCandidates,
} from "../hooks/useTax";
import type { RealizedGain } from "../api/types";
import { StatTile } from "../components/ui/StatTile";
import { fiscalYearLabel, formatMoney as formatMarketMoney, formatNumber } from "../market/format";
import { useMarket } from "../market/MarketProvider";

function formatMoney(value: number): string {
  return formatMarketMoney(value, { maximumFractionDigits: 2 });
}

function gainClass(value: number): string {
  if (value > 0) return "text-green-600";
  if (value < 0) return "text-red-600";
  return "text-slate-700";
}

function currentTaxYear(startMonth: number): number {
  const now = new Date();
  return now.getMonth() + 1 >= startMonth ? now.getFullYear() : now.getFullYear() - 1;
}

type IndicativeTax = {
  short_term_rate: number;
  long_term_rate: number;
  long_term_exemption: number;
  short_term_tax: number;
  long_term_tax: number;
  total_tax: number;
  notes?: string[];
};

export function TaxPage() {
  const market = useMarket();
  const india = market.tax_regime === "IN";
  const startMonth = market.fiscal_year_start_month;
  const thisYear = currentTaxYear(startMonth);
  const yearOptions = [thisYear, thisYear - 1, thisYear - 2, thisYear - 3];
  const yearLabel = (y: number) => fiscalYearLabel(new Date(y, startMonth - 1, 1));
  const [year, setYear] = useState(thisYear);
  const { realized, loading: realizedLoading, error: realizedError, refetch: refetchRealized } = useRealizedGains(year);
  const { candidates, loading: candidatesLoading, error: candidatesError, refetch: refetchCandidates } = useWashCandidates(year);
  const { download, downloading, error: downloadError } = useDownloadRealizedCsv();
  const { download: download112a, downloading: downloading112a, error: download112aError } = useDownloadSchedule112aCsv();
  const { submit: recompute, submitting: recomputing, error: recomputeError } = useRecomputeTax();
  const { summary: bySymbol, refetch: refetchBySymbol } = useRealizedSummary(year);
  const [minLossPct, setMinLossPct] = useState(5);
  const { harvest, loading: harvestLoading, refetch: refetchHarvest } = useHarvestCandidates(minLossPct);
  const indicative = (bySymbol as { indicative_tax?: IndicativeTax | null } | undefined)?.indicative_tax ?? null;

  async function handleRecompute() {
    await recompute();
    refetchRealized();
    refetchCandidates();
    refetchBySymbol();
    refetchHarvest();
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
          {india && (
            <Button
              variant="secondary"
              onClick={() => download112a(year)}
              disabled={downloading112a}
              title="Long-term listed equity disposals only; FMV 31-Jan-2018 blank until sourced"
            >
              {downloading112a ? "Downloading…" : "Schedule 112A CSV"}
            </Button>
          )}
          <Button variant="secondary" onClick={handleRecompute} disabled={recomputing}>
            {recomputing ? "Recomputing…" : "Recompute"}
          </Button>
        </div>
      </div>

      {india ? (
        <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800" role="status">
          Indicative capital gains and tax on listed equity (STT paid) for your records and CA — not a tax computation or
          filing. FIFO cost basis; LTCG means held more than 12 months. Does not apply set-off, carry-forward, surcharge,
          cess, STT, or 31 Jan 2018 cost grandfathering. Schedule 112A worksheet CSV is available (FIFO cost; no 31-Jan-2018 FMV grandfathering).
        </div>
      ) : (
        <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800" role="status">
          Candidate flags for your CPA. Not a determination under IRC Section 1091. Not a Form 1099-B — your broker's
          own tax documents govern. FIFO cost basis only; specific-lot selection isn't implemented yet.
        </div>
      )}

      {india && (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {(["ST", "LT"] as const).map((term) => (
            <StatTile
              key={term}
              label={`${term}CG — ${yearLabel(year)}`}
              value={formatMoney(totalFor(term))}
              valueClassName={gainClass(totalFor(term))}
            />
          ))}
          {indicative && (
            <>
              <StatTile
                label="Indicative tax (headline)"
                value={formatMoney(indicative.total_tax)}
                hint={`STCG ${(indicative.short_term_rate * 100).toFixed(1)}% · LTCG ${(indicative.long_term_rate * 100).toFixed(1)}% after ₹${formatNumber(indicative.long_term_exemption)} exemption`}
              />
              <StatTile
                label="STCG tax / LTCG tax"
                value={`${formatMoney(indicative.short_term_tax)} / ${formatMoney(indicative.long_term_tax)}`}
              />
            </>
          )}
        </div>
      )}

      {india && indicative?.notes && indicative.notes.length > 0 && (
        <ul className="list-disc space-y-1 pl-5 text-xs text-slate-500">
          {indicative.notes.map((note) => (
            <li key={note}>{note}</li>
          ))}
        </ul>
      )}

      {realizedError && <ErrorBanner message={realizedError.message} />}
      {candidatesError && <ErrorBanner message={candidatesError.message} />}
      {downloadError && <ErrorBanner message={downloadError.message} />}
      {download112aError && <ErrorBanner message={download112aError.message} />}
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

      {bySymbol && bySymbol.by_symbol.length > 0 && (
        <Card title={`Realized by symbol — ${bySymbol.year_label}`}>
          <Table
            rows={bySymbol.by_symbol}
            rowKey={(row) => row.symbol}
            columns={[
              { key: "symbol", header: "Symbol", render: (row) => <span className="font-medium">{row.symbol}</span> },
              { key: "qty", header: "Qty sold", render: (row) => formatNumber(row.quantity) },
              { key: "st", header: bySymbol.short_term_label, render: (row) => <span className={gainClass(row.short_term)}>{formatMoney(row.short_term)}</span> },
              { key: "lt", header: bySymbol.long_term_label, render: (row) => <span className={gainClass(row.long_term)}>{formatMoney(row.long_term)}</span> },
              { key: "total", header: "Total", render: (row) => <span className={`font-medium ${gainClass(row.realized)}`}>{formatMoney(row.realized)}</span> },
            ]}
          />
        </Card>
      )}

      <Card title="Tax-loss harvesting candidates">
        <div className="mb-3 flex flex-wrap items-center gap-3 text-sm text-slate-600">
          <span>Open positions at a loss of at least</span>
          <select
            aria-label="Minimum loss"
            className="rounded-lg border border-slate-300 px-2 py-1 text-sm"
            value={minLossPct}
            onChange={(e) => setMinLossPct(Number(e.target.value))}
          >
            {[1, 5, 10, 20].map((pct) => (
              <option key={pct} value={pct}>
                {pct}%
              </option>
            ))}
          </select>
          {harvest && <span className="text-xs text-slate-400">as of {harvest.as_of}</span>}
        </div>
        {harvestLoading ? (
          <p className="py-6 text-center text-sm text-slate-400">Loading…</p>
        ) : harvest ? (
          <>
            <Table
              rows={harvest.candidates}
              rowKey={(row) => `${row.account_id}-${row.symbol}`}
              emptyMessage="No open position is at that loss right now."
              columns={[
                { key: "symbol", header: "Symbol", render: (row) => <span className="font-medium">{row.symbol}</span> },
                { key: "account", header: "Account", render: (row) => row.account_name },
                { key: "qty", header: "Qty", render: (row) => formatNumber(row.quantity) },
                { key: "cost", header: "Avg cost", render: (row) => formatMoney(row.average_cost) },
                { key: "last", header: "Last", render: (row) => formatMoney(row.last_price) },
                {
                  key: "loss",
                  header: "Unrealized",
                  render: (row) => (
                    <span className="text-red-600">
                      {formatMoney(row.unrealized_loss)} ({row.unrealized_loss_pct.toFixed(1)}%)
                    </span>
                  ),
                },
                { key: "st", header: `If sold: ${harvest.short_term_label}`, render: (row) => formatMoney(row.short_term_part) },
                { key: "lt", header: harvest.long_term_label, render: (row) => formatMoney(row.long_term_part) },
                {
                  key: "held",
                  header: "Held",
                  render: (row) => (row.days_held_min === row.days_held_max ? `${row.days_held_min}d` : `${row.days_held_min}–${row.days_held_max}d`),
                },
                {
                  key: "liquidity",
                  header: "Liquidity",
                  render: (row) =>
                    row.liquidity === "ok" ? (
                      <span className="text-green-700">OK</span>
                    ) : row.liquidity === "low" ? (
                      <span className="text-amber-700" title={`~${formatNumber(row.avg_daily_volume ?? 0)} shares/day`}>
                        Low
                      </span>
                    ) : (
                      <span className="text-slate-400">Unknown</span>
                    ),
                },
              ]}
            />
            <ul className="mt-3 list-disc space-y-1 pl-5 text-xs text-slate-500">
              {harvest.rule_notes.map((note) => (
                <li key={note}>{note}</li>
              ))}
              <li>A sale realizes losses lot by lot (FIFO); the split above is what selling the whole position today would book. Information for planning, not a recommendation to sell.</li>
            </ul>
            {harvest.skipped_no_price.length > 0 && (
              <p className="mt-2 text-xs text-amber-700">
                No price data yet for {harvest.skipped_no_price.join(", ")} — fetch prices on Holdings to include them.
              </p>
            )}
          </>
        ) : null}
      </Card>
    </div>
  );
}
