import { Card } from "./ui/Card";
import { Spinner } from "./ui/Spinner";
import { ErrorBanner } from "./ui/ErrorBanner";
import { StatTile } from "./ui/StatTile";
import { formatCompactMoney, formatMoney as formatCurrency, formatNumber } from "../market/format";

type DividendRow = { date: string; amount: number };
type SplitRow = { date: string; ratio: number };

/** Core + extended fundamentals fields from GET /market_data/fundamentals/:symbol */
export type RichFundamentals = {
  symbol: string;
  market_cap: number | null;
  trailing_pe: number | null;
  price_to_book: number | null;
  trailing_eps: number | null;
  dividend_yield_pct: number | null;
  source: string;
  enterprise_value?: number | null;
  forward_pe?: number | null;
  peg_ratio?: number | null;
  price_to_sales?: number | null;
  ev_to_ebitda?: number | null;
  book_value?: number | null;
  roe?: number | null;
  roa?: number | null;
  profit_margin?: number | null;
  operating_margin?: number | null;
  gross_margin?: number | null;
  revenue_growth?: number | null;
  earnings_growth?: number | null;
  free_cash_flow?: number | null;
  debt_to_equity?: number | null;
  current_ratio?: number | null;
  quick_ratio?: number | null;
  total_cash?: number | null;
  total_debt?: number | null;
  beta?: number | null;
  shares_outstanding?: number | null;
  float_shares?: number | null;
  institutional_pct?: number | null;
  insider_pct?: number | null;
  dividend_rate?: number | null;
  payout_ratio?: number | null;
  five_year_avg_dividend_yield?: number | null;
  ex_dividend_date?: string | null;
  last_split_factor?: string | null;
  last_split_date?: string | null;
  recent_dividends?: DividendRow[];
  recent_splits?: SplitRow[];
};

function formatUsd(value: number): string {
  return formatCurrency(value, { minimumFractionDigits: 2, maximumFractionDigits: 2, useGrouping: false });
}

function formatCompactUsd(value: number): string {
  return formatCompactMoney(value);
}

function formatFundamental(value: number | null | undefined, formatter: (v: number) => string): string {
  return value === null || value === undefined ? "—" : formatter(value);
}

type Props = {
  fundamentals: RichFundamentals | null;
  loading: boolean;
  error: Error | null;
};

export function FinancialsPanel({ fundamentals, loading, error }: Props) {
  if (loading) {
    return (
      <Card title="Fundamentals">
        <Spinner />
      </Card>
    );
  }
  if (error) {
    return (
      <Card title="Fundamentals">
        <ErrorBanner message={error.message} />
      </Card>
    );
  }

  return (
    <div className="space-y-4">
      <Card title="Valuation">
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
          <StatTile label="Market Cap" value={formatFundamental(fundamentals?.market_cap ?? null, formatCompactUsd)} />
          <StatTile label="Enterprise Value" value={formatFundamental(fundamentals?.enterprise_value ?? null, formatCompactUsd)} />
          <StatTile label="Trailing P/E" value={formatFundamental(fundamentals?.trailing_pe ?? null, (v) => v.toFixed(1))} />
          <StatTile label="Forward P/E" value={formatFundamental(fundamentals?.forward_pe ?? null, (v) => v.toFixed(1))} />
          <StatTile label="PEG" value={formatFundamental(fundamentals?.peg_ratio ?? null, (v) => v.toFixed(2))} />
          <StatTile label="Price/Book" value={formatFundamental(fundamentals?.price_to_book ?? null, (v) => v.toFixed(2))} />
          <StatTile label="Price/Sales" value={formatFundamental(fundamentals?.price_to_sales ?? null, (v) => v.toFixed(2))} />
          <StatTile label="EV/EBITDA" value={formatFundamental(fundamentals?.ev_to_ebitda ?? null, (v) => v.toFixed(1))} />
          <StatTile label="Trailing EPS" value={formatFundamental(fundamentals?.trailing_eps ?? null, formatUsd)} />
          <StatTile label="Book Value/Share" value={formatFundamental(fundamentals?.book_value ?? null, formatUsd)} />
        </div>
      </Card>

      <Card title="Profitability & growth">
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
          <StatTile label="ROE" value={formatFundamental(fundamentals?.roe ?? null, (v) => `${(v * 100).toFixed(1)}%`)} />
          <StatTile label="ROA" value={formatFundamental(fundamentals?.roa ?? null, (v) => `${(v * 100).toFixed(1)}%`)} />
          <StatTile label="Profit Margin" value={formatFundamental(fundamentals?.profit_margin ?? null, (v) => `${(v * 100).toFixed(1)}%`)} />
          <StatTile label="Operating Margin" value={formatFundamental(fundamentals?.operating_margin ?? null, (v) => `${(v * 100).toFixed(1)}%`)} />
          <StatTile label="Gross Margin" value={formatFundamental(fundamentals?.gross_margin ?? null, (v) => `${(v * 100).toFixed(1)}%`)} />
          <StatTile label="Revenue Growth (YoY)" value={formatFundamental(fundamentals?.revenue_growth ?? null, (v) => `${(v * 100).toFixed(1)}%`)} />
          <StatTile label="Earnings Growth (YoY)" value={formatFundamental(fundamentals?.earnings_growth ?? null, (v) => `${(v * 100).toFixed(1)}%`)} />
          <StatTile label="Free Cash Flow" value={formatFundamental(fundamentals?.free_cash_flow ?? null, formatCompactUsd)} />
        </div>
      </Card>

      <Card title="Balance sheet & risk">
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
          <StatTile label="Debt/Equity" value={formatFundamental(fundamentals?.debt_to_equity ?? null, (v) => `${(v / 100).toFixed(2)}x`)} />
          <StatTile label="Current Ratio" value={formatFundamental(fundamentals?.current_ratio ?? null, (v) => v.toFixed(2))} />
          <StatTile label="Quick Ratio" value={formatFundamental(fundamentals?.quick_ratio ?? null, (v) => v.toFixed(2))} />
          <StatTile label="Total Cash" value={formatFundamental(fundamentals?.total_cash ?? null, formatCompactUsd)} />
          <StatTile label="Total Debt" value={formatFundamental(fundamentals?.total_debt ?? null, formatCompactUsd)} />
          <StatTile label="Beta" value={formatFundamental(fundamentals?.beta ?? null, (v) => v.toFixed(2))} />
        </div>
      </Card>

      <Card title="Ownership">
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
          <StatTile
            label="Shares Outstanding"
            value={formatFundamental(fundamentals?.shares_outstanding ?? null, (v) => formatNumber(v, { maximumFractionDigits: 0 }))}
          />
          <StatTile
            label="Float"
            value={formatFundamental(fundamentals?.float_shares ?? null, (v) => formatNumber(v, { maximumFractionDigits: 0 }))}
          />
          <StatTile
            label="Institutional Ownership"
            value={formatFundamental(fundamentals?.institutional_pct ?? null, (v) => `${(v * 100).toFixed(1)}%`)}
          />
          <StatTile
            label="Insider Ownership"
            value={formatFundamental(fundamentals?.insider_pct ?? null, (v) => `${(v * 100).toFixed(1)}%`)}
          />
        </div>
        <p className="mt-2 text-xs text-slate-400">
          Institutional and insider percentages are as reported (can exceed 100% with share lending).
        </p>
      </Card>

      <Card title="Dividends">
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">
          <StatTile
            label="Dividend Yield"
            value={formatFundamental(fundamentals?.dividend_yield_pct ?? null, (v) => `${v.toFixed(2)}%`)}
          />
          <StatTile label="Dividend Rate (annual)" value={formatFundamental(fundamentals?.dividend_rate ?? null, formatUsd)} />
          <StatTile
            label="Payout Ratio"
            value={formatFundamental(fundamentals?.payout_ratio ?? null, (v) => `${(v * 100).toFixed(1)}%`)}
          />
          <StatTile
            label="5Y Avg Yield"
            value={formatFundamental(fundamentals?.five_year_avg_dividend_yield ?? null, (v) => `${v.toFixed(2)}%`)}
          />
          <StatTile label="Ex-Dividend Date" value={fundamentals?.ex_dividend_date ? fundamentals.ex_dividend_date : "—"} />
        </div>
        {(fundamentals?.recent_dividends?.length ?? 0) > 0 && (
          <div className="mt-4 overflow-x-auto">
            <p className="mb-2 text-xs font-medium text-slate-500">Recent dividend payments</p>
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead>
                <tr className="text-left text-slate-500">
                  <th className="px-2 py-1 font-medium">Date</th>
                  <th className="px-2 py-1 font-medium">Amount</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {fundamentals!.recent_dividends!.map((row) => (
                  <tr key={row.date}>
                    <td className="px-2 py-1 text-slate-700">{row.date}</td>
                    <td className="px-2 py-1 text-slate-900">{formatUsd(row.amount)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Card title="Splits & corporate actions">
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
          <StatTile label="Last Split Factor" value={fundamentals?.last_split_factor ?? "—"} />
          <StatTile label="Last Split Date" value={fundamentals?.last_split_date ?? "—"} />
        </div>
        {(fundamentals?.recent_splits?.length ?? 0) > 0 ? (
          <div className="mt-4 overflow-x-auto">
            <p className="mb-2 text-xs font-medium text-slate-500">Recent splits</p>
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead>
                <tr className="text-left text-slate-500">
                  <th className="px-2 py-1 font-medium">Date</th>
                  <th className="px-2 py-1 font-medium">Ratio</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {fundamentals!.recent_splits!.map((row) => (
                  <tr key={row.date}>
                    <td className="px-2 py-1 text-slate-700">{row.date}</td>
                    <td className="px-2 py-1 text-slate-900">{row.ratio.toFixed(4)}×</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="mt-3 text-sm text-slate-400">No recent stock splits reported in the available history.</p>
        )}
      </Card>

      <p className="text-xs text-slate-400">
        Figures from market data sources (Yahoo via yfinance). A dash means the field is not reported. Debt/Equity is shown as
        a multiple (Yahoo percentage-style: 150 → 1.50×). Bonus issues are not always labeled separately from splits on the
        free feed.
      </p>
    </div>
  );
}
