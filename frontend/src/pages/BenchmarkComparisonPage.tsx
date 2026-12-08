import { useEffect, useState } from "react";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { StatTile } from "../components/ui/StatTile";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { ComparisonLineChart } from "../components/performance/ComparisonLineChart";
import { useAccounts } from "../hooks/usePortfolio";
import { useBenchmarkComparison } from "../hooks/useBenchmark";
import type { BenchmarkComparisonResponse } from "../api/types";
import { useMarket } from "../market/MarketProvider";

// Extra quick picks per market; the market benchmark always comes first.
const EXTRA_BENCHMARKS: Record<string, string[]> = {
  US: ["QQQ", "IWM", "SPY"],
  IN: ["NIFTYBEES", "BANKBEES"],
};

function formatPct(value: number): string {
  return `${(value * 100).toFixed(2)}%`;
}

function pnlClass(value: number): string {
  if (value > 0) return "text-green-600";
  if (value < 0) return "text-red-600";
  return undefined as unknown as string;
}

function describeResult(result: BenchmarkComparisonResponse): string {
  const outperformed = result.excess_return > 0;
  const excessPct = formatPct(Math.abs(result.excess_return));
  const lines = [
    outperformed
      ? `Your portfolio has outperformed ${result.benchmark_symbol} by ${excessPct} over this period (excess return).`
      : `Your portfolio has underperformed ${result.benchmark_symbol} by ${excessPct} over this period (excess return).`,
  ];

  if (result.beta !== null) {
    if (result.beta > 1.15) {
      lines.push(
        `Its beta of ${result.beta.toFixed(2)} means it has swung more than ${result.benchmark_symbol} — larger moves in both directions.`,
      );
    } else if (result.beta < 0.85) {
      lines.push(
        `Its beta of ${result.beta.toFixed(2)} means it has swung less than ${result.benchmark_symbol} — smaller moves in both directions.`,
      );
    } else {
      lines.push(`Its beta of ${result.beta.toFixed(2)} means it has moved roughly in line with ${result.benchmark_symbol}.`);
    }
  } else {
    lines.push(`Beta isn't available — ${result.benchmark_symbol} showed no real variation over this period.`);
  }

  if (result.correlation !== null) {
    const abs = Math.abs(result.correlation);
    if (abs > 0.7) {
      lines.push(`The two have closely tracked each other (correlation ${result.correlation.toFixed(2)}).`);
    } else if (abs > 0.3) {
      lines.push(`The two have somewhat tracked each other (correlation ${result.correlation.toFixed(2)}).`);
    } else {
      lines.push(`The two have moved largely independently of each other (correlation ${result.correlation.toFixed(2)}).`);
    }
  }

  return lines.join(" ");
}

export function BenchmarkComparisonPage() {
  const { accounts } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const resolvedAccountId = accountId ?? accounts[0]?.id ?? null;
  useEffect(() => {
    if (accountId === null && accounts.length > 0) {
      setAccountId(accounts[0].id);
    }
  }, [accounts, accountId]);

  const market = useMarket();
  const quickBenchmarks = [market.benchmark.symbol, ...(EXTRA_BENCHMARKS[market.code] ?? [])];
  const [benchmarkSymbol, setBenchmarkSymbol] = useState(market.benchmark.symbol);
  const { data, loading, error, compare } = useBenchmarkComparison();

  async function handleCompare() {
    if (!resolvedAccountId) return;
    await compare(resolvedAccountId, benchmarkSymbol);
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold text-slate-900">Benchmark Comparison</h1>
      <p className="text-sm text-slate-500">
        Compares your account's real, cost-basis-weighted return against a real market index over the same
        ingested price history. <strong>Total return</strong> is absolute; <strong>excess return</strong> is
        portfolio minus benchmark over the aligned window — not the equal-weighted proxy used elsewhere for
        factor models.
      </p>

      <Card title="Compare">
        <div className="flex flex-wrap items-end gap-3">
          <div>
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">Account</label>
            <AccountSelector accounts={accounts} selectedId={resolvedAccountId} onChange={setAccountId} />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
              Benchmark symbol
            </label>
            <div className="flex gap-2">
              <input
                type="text"
                className="w-28 rounded-lg border border-slate-300 p-2 text-sm uppercase"
                value={benchmarkSymbol}
                onChange={(e) => setBenchmarkSymbol(e.target.value.toUpperCase())}
              />
              {quickBenchmarks.map((symbol) => (
                <button
                  key={symbol}
                  type="button"
                  onClick={() => setBenchmarkSymbol(symbol)}
                  className={`rounded-full border px-3 py-1 text-xs font-medium ${
                    benchmarkSymbol === symbol
                      ? "border-brand-600 bg-brand-50 text-brand-700"
                      : "border-slate-300 text-slate-600"
                  }`}
                >
                  {symbol}
                </button>
              ))}
            </div>
          </div>
          <Button onClick={handleCompare} disabled={!resolvedAccountId || loading}>
            {loading ? "Comparing…" : "Compare"}
          </Button>
        </div>
        {error && <ErrorBanner message={error.message} />}
      </Card>

      {data && (
        <>
          <Card title={`Portfolio vs. ${data.benchmark_symbol}`}>
            <ComparisonLineChart
              seriesA={data.portfolio_cumulative_returns}
              seriesB={data.benchmark_cumulative_returns}
              labelA="Your portfolio"
              labelB={data.benchmark_symbol}
              labels={data.dates}
              valueFormatter={formatPct}
            />
          </Card>

          <Card title="Summary">
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
              <StatTile
                label="Portfolio return (absolute)"
                value={formatPct(data.total_portfolio_return)}
                valueClassName={pnlClass(data.total_portfolio_return)}
              />
              <StatTile
                label={`${data.benchmark_symbol} return (absolute)`}
                value={formatPct(data.total_benchmark_return)}
                valueClassName={pnlClass(data.total_benchmark_return)}
              />
              <StatTile
                label="Excess return (relative)"
                value={formatPct(data.excess_return)}
                valueClassName={pnlClass(data.excess_return)}
                hint="portfolio − benchmark over the same dates"
              />
              <StatTile label="Beta" value={data.beta !== null ? data.beta.toFixed(2) : "—"} />
            </div>
            <p className="mt-3 text-sm text-slate-700">{describeResult(data)}</p>
          </Card>
        </>
      )}
    </div>
  );
}
