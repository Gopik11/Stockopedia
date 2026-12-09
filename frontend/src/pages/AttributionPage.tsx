import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { StatTile } from "../components/ui/StatTile";
import { GroupAttributionChart } from "../components/attribution/GroupAttributionChart";
import { ContributionTable } from "../components/attribution/ContributionTable";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { useAttribution } from "../hooks/useAttribution";
import { useAccounts, usePositionsSummary } from "../hooks/usePortfolio";
import { getActiveMarket } from "../market/format";

/** "SYMBOL: value" split on the LAST colon, so exchange-prefixed symbols
 * like "NSE:TCS: 3400" keep their prefix. */
function splitLine(line: string): [string, string | undefined] {
  const at = line.lastIndexOf(":");
  return at < 0 ? [line, undefined] : [line.slice(0, at), line.slice(at + 1)];
}

// Sample inputs per market (lab format only — not a live portfolio stream).
const SAMPLE_INPUTS: Record<string, { start: string; end: string; weights: string; sectors: string }> = {
  US: {
    start: "AAPL: 150\nMSFT: 300",
    end: "AAPL: 165\nMSFT: 285",
    weights: "AAPL: 60\nMSFT: 40",
    sectors: "AAPL: Technology\nMSFT: Technology",
  },
  IN: {
    start: "NSE:TCS: 3400\nNSE:HDFCBANK: 1600",
    end: "NSE:TCS: 3550\nNSE:HDFCBANK: 1560",
    weights: "NSE:TCS: 60\nNSE:HDFCBANK: 40",
    sectors: "NSE:TCS: Information Technology\nNSE:HDFCBANK: Financial Services",
  },
};

function parseKeyValuePairs(input: string): Record<string, number> {
  const result: Record<string, number> = {};
  for (const line of input.split("\n")) {
    const [key, value] = splitLine(line);
    if (!key || value === undefined) continue;
    const parsed = Number(value.trim());
    if (!Number.isNaN(parsed)) result[key.trim()] = parsed;
  }
  return result;
}

function parseSectors(input: string): Record<string, string> {
  const result: Record<string, string> = {};
  for (const line of input.split("\n")) {
    const [symbol, sector] = splitLine(line);
    if (!symbol || !sector) continue;
    result[symbol.trim()] = sector.trim();
  }
  return result;
}

export function AttributionPage() {
  const sample = SAMPLE_INPUTS[getActiveMarket().code] ?? SAMPLE_INPUTS.US;
  const [startPricesInput, setStartPricesInput] = useState(sample.start);
  const [endPricesInput, setEndPricesInput] = useState(sample.end);
  const [weightsInput, setWeightsInput] = useState(sample.weights);
  const [sectorsInput, setSectorsInput] = useState(sample.sectors);
  // Decimal form: 0.02 = +2% benchmark over the same window. Empty / 0 means
  // excess return equals absolute portfolio return (no benchmark subtraction).
  const [benchmarkReturnInput, setBenchmarkReturnInput] = useState("0");

  const { accounts } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const resolvedAccountId = accountId ?? accounts[0]?.id ?? null;
  useEffect(() => {
    if (accountId === null && accounts.length > 0) setAccountId(accounts[0].id);
  }, [accounts, accountId]);
  const { summary } = usePositionsSummary(resolvedAccountId ?? undefined);

  const { data, loading, error, compute } = useAttribution();

  function loadFromHoldings() {
    const held = summary.positions.filter((p) => p.quantity > 0);
    if (held.length === 0) return;

    // Start ≈ avg cost (book basis); end ≈ last ingested close when available.
    const startLines = held.map((p) => `${p.symbol}: ${p.avg_cost}`);
    const endLines = held.map((p) => `${p.symbol}: ${p.last_price ?? p.avg_cost}`);
    const total = held.reduce((s, p) => s + p.invested_value, 0) || 1;
    const weightLines = held.map((p) => `${p.symbol}: ${((p.invested_value / total) * 100).toFixed(2)}`);
    const sectorLines = held
      .filter((p) => p.sector)
      .map((p) => `${p.symbol}: ${p.sector}`);

    setStartPricesInput(startLines.join("\n"));
    setEndPricesInput(endLines.join("\n"));
    setWeightsInput(weightLines.join("\n"));
    if (sectorLines.length) setSectorsInput(sectorLines.join("\n"));
  }

  async function handleCompute() {
    const benchmark_return = Number(benchmarkReturnInput);
    await compute({
      start_prices: parseKeyValuePairs(startPricesInput),
      end_prices: parseKeyValuePairs(endPricesInput),
      start_weights: parseKeyValuePairs(weightsInput),
      sectors: parseSectors(sectorsInput),
      benchmark_return: Number.isFinite(benchmark_return) ? benchmark_return : 0,
    });
  }

  const benchmarkUsed =
    data != null ? Math.abs((data.portfolio_return ?? 0) - (data.relative_return ?? 0)) > 1e-12 : false;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold text-slate-900">Attribution Calculator</h1>
      <div className="rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-700" role="status">
        Lab calculator for a chosen price window. Prefer{" "}
        <Link className="font-semibold text-brand-700 underline" to="/benchmark">
          Performance (Benchmark Comparison)
        </Link>{" "}
        for real cost-basis-weighted return vs an index over ingested history.
        Use <strong>Load from holdings</strong> below to seed this form from your book (avg cost → last close).
      </div>

      <Card title="Inputs">
        <div className="mb-4 flex flex-wrap items-end gap-3">
          <div>
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">Account</label>
            <AccountSelector accounts={accounts} selectedId={resolvedAccountId} onChange={setAccountId} />
          </div>
          <Button type="button" variant="secondary" onClick={loadFromHoldings} disabled={!resolvedAccountId || summary.positions.length === 0}>
            Load from holdings
          </Button>
        </div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
              Start Prices
            </label>
            <textarea
              className="w-full rounded-lg border border-slate-300 p-3 font-mono text-xs"
              rows={3}
              value={startPricesInput}
              onChange={(e) => setStartPricesInput(e.target.value)}
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
              End Prices
            </label>
            <textarea
              className="w-full rounded-lg border border-slate-300 p-3 font-mono text-xs"
              rows={3}
              value={endPricesInput}
              onChange={(e) => setEndPricesInput(e.target.value)}
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
              Starting Weights
            </label>
            <textarea
              className="w-full rounded-lg border border-slate-300 p-3 font-mono text-xs"
              rows={3}
              value={weightsInput}
              onChange={(e) => setWeightsInput(e.target.value)}
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
              Sectors
            </label>
            <textarea
              className="w-full rounded-lg border border-slate-300 p-3 font-mono text-xs"
              rows={3}
              value={sectorsInput}
              onChange={(e) => setSectorsInput(e.target.value)}
            />
          </div>
          <div className="sm:col-span-2">
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
              Benchmark return over same window (decimal, e.g. 0.02 for +2%)
            </label>
            <input
              type="number"
              step="0.001"
              className="w-full max-w-xs rounded-lg border border-slate-300 p-2 font-mono text-sm"
              value={benchmarkReturnInput}
              onChange={(e) => setBenchmarkReturnInput(e.target.value)}
            />
            <p className="mt-1 text-xs text-slate-400">
              Leave at 0 to compute absolute portfolio return only. Excess = portfolio − benchmark.
            </p>
          </div>
        </div>
        <div className="mt-3">
          <Button onClick={handleCompute} disabled={loading}>
            {loading ? "Computing…" : "Compute Attribution"}
          </Button>
        </div>
        {error && <ErrorBanner message={error.message} />}
      </Card>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <StatTile
          label="Portfolio return (absolute)"
          value={data ? `${(data.portfolio_return * 100).toFixed(2)}%` : "—"}
          hint="Weighted sum of position returns from the inputs above"
        />
        <StatTile
          label={benchmarkUsed ? "Excess vs benchmark (relative)" : "Excess vs benchmark"}
          value={data ? `${(data.relative_return * 100).toFixed(2)}%` : "—"}
          hint={
            data
              ? benchmarkUsed
                ? "portfolio return − benchmark return for the same window"
                : "Equals absolute return because benchmark return is 0 — enter a benchmark % above to measure excess"
              : undefined
          }
        />
      </div>

      <Card title="Sector Attribution">
        <GroupAttributionChart data={data?.sector_attribution ?? {}} />
      </Card>

      <Card title="Factor Attribution">
        <GroupAttributionChart data={data?.factor_attribution ?? {}} />
      </Card>

      <Card title="Position Contributions">
        <ContributionTable contributions={data?.position_contributions ?? {}} />
      </Card>
    </div>
  );
}
