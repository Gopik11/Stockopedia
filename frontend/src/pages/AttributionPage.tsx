import { useState } from "react";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { StatTile } from "../components/ui/StatTile";
import { GroupAttributionChart } from "../components/attribution/GroupAttributionChart";
import { ContributionTable } from "../components/attribution/ContributionTable";
import { useAttribution } from "../hooks/useAttribution";

function parseKeyValuePairs(input: string): Record<string, number> {
  const result: Record<string, number> = {};
  for (const line of input.split("\n")) {
    const [key, value] = line.split(":");
    if (!key || value === undefined) continue;
    const parsed = Number(value.trim());
    if (!Number.isNaN(parsed)) result[key.trim()] = parsed;
  }
  return result;
}

function parseSectors(input: string): Record<string, string> {
  const result: Record<string, string> = {};
  for (const line of input.split("\n")) {
    const [symbol, sector] = line.split(":");
    if (!symbol || !sector) continue;
    result[symbol.trim()] = sector.trim();
  }
  return result;
}

export function AttributionPage() {
  const [startPricesInput, setStartPricesInput] = useState("AAPL: 150\nMSFT: 300");
  const [endPricesInput, setEndPricesInput] = useState("AAPL: 165\nMSFT: 285");
  const [weightsInput, setWeightsInput] = useState("AAPL: 60\nMSFT: 40");
  const [sectorsInput, setSectorsInput] = useState("AAPL: Technology\nMSFT: Technology");

  const { data, loading, error, compute } = useAttribution();

  async function handleCompute() {
    await compute({
      start_prices: parseKeyValuePairs(startPricesInput),
      end_prices: parseKeyValuePairs(endPricesInput),
      start_weights: parseKeyValuePairs(weightsInput),
      sectors: parseSectors(sectorsInput),
    });
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold text-slate-900">Performance Attribution</h1>

      <Card title="Inputs">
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
        </div>
        <div className="mt-3">
          <Button onClick={handleCompute} disabled={loading}>
            {loading ? "Computing…" : "Compute Attribution"}
          </Button>
        </div>
        {error && <ErrorBanner message={error.message} />}
      </Card>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <StatTile label="Portfolio Return" value={data ? `${(data.portfolio_return * 100).toFixed(2)}%` : "—"} />
        <StatTile label="Relative Return" value={data ? `${(data.relative_return * 100).toFixed(2)}%` : "—"} />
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
