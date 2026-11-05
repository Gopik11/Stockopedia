import { useEffect, useState } from "react";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { StatTile } from "../components/ui/StatTile";
import { Spinner } from "../components/ui/Spinner";
import { useModelPortfolioBuilder, useModelPortfolioSectors, useSavedInvestorProfile } from "../hooks/useModelPortfolio";
import type {
  CapPreference,
  ContributionFrequency,
  DividendPreference,
  LiquidityTolerance,
  ModelPortfolioHolding,
  ReturnExpectation,
  RiskTolerance,
  TimeHorizon,
} from "../api/types";
import { formatCompactMoney, formatMoney, getActiveMarket } from "../market/format";

function formatPct(value: number): string {
  return `${(value * 100).toFixed(1)}%`;
}

function formatUsd(value: number): string {
  return formatMoney(value, { maximumFractionDigits: 0 });
}

function formatMarketCap(value: number): string {
  if (getActiveMarket().currency !== "USD") return formatCompactMoney(value);
  if (value >= 1e12) return `$${(value / 1e12).toFixed(1)}T`;
  if (value >= 1e9) return `$${(value / 1e9).toFixed(1)}B`;
  if (value >= 1e6) return `$${(value / 1e6).toFixed(0)}M`;
  return formatUsd(value);
}

function toggleInList(list: string[], value: string): string[] {
  return list.includes(value) ? list.filter((v) => v !== value) : [...list, value];
}

function labelClassFor(label: string): string {
  if (
    label.includes("strengthening") ||
    label.includes("Accumulation") ||
    label === "Volatility calm" ||
    label === "Valuation appears modest"
  ) {
    return "border-green-200 bg-green-50 text-green-800";
  }
  if (
    label.includes("weakening") ||
    label.includes("elevated") ||
    label.includes("Elevated") ||
    label === "Valuation appears elevated"
  ) {
    return "border-red-200 bg-red-50 text-red-800";
  }
  if (label.includes("unavailable")) {
    return "border-slate-200 bg-slate-50 text-slate-500";
  }
  return "border-slate-200 bg-slate-50 text-slate-700";
}

function HoldingCard({ holding }: { holding: ModelPortfolioHolding }) {
  return (
    <div className="rounded-lg border border-slate-200 p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="text-base font-semibold text-slate-900">
            {holding.symbol} <span className="font-normal text-slate-500">— {holding.name}</span>
          </p>
          <p className="text-xs uppercase tracking-wide text-slate-400">{holding.sector ?? "Unclassified"}</p>
        </div>
        <div className="text-right">
          <p className="text-lg font-semibold text-slate-900">{formatPct(holding.weight)}</p>
          <p className="text-xs text-slate-500">{formatUsd(holding.allocated_amount)}</p>
        </div>
      </div>

      <div className="mt-2 flex flex-wrap gap-2">
        <span className={`rounded-full border px-2 py-0.5 text-xs font-medium ${labelClassFor(holding.momentum_label)}`}>
          {holding.momentum_label}
        </span>
        <span className={`rounded-full border px-2 py-0.5 text-xs font-medium ${labelClassFor(holding.volatility_label)}`}>
          {holding.volatility_label}
        </span>
        {holding.regime_label && (
          <span className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-xs font-medium text-slate-700">
            Regime: {holding.regime_label}
          </span>
        )}
        <span className={`rounded-full border px-2 py-0.5 text-xs font-medium ${labelClassFor(holding.valuation_label)}`}>
          {holding.valuation_label}
          {holding.trailing_pe !== null && ` (P/E ${holding.trailing_pe.toFixed(1)})`}
        </span>
        {holding.cap_bucket && (
          <span className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-xs font-medium text-slate-700">
            {holding.cap_bucket}
            {holding.market_cap !== null && ` (${formatMarketCap(holding.market_cap)})`}
          </span>
        )}
        {holding.dividend_label && (
          <span className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-xs font-medium text-slate-700">
            {holding.dividend_label}
            {holding.dividend_yield_pct !== null && holding.dividend_yield_pct > 0 && ` (${holding.dividend_yield_pct.toFixed(2)}%)`}
          </span>
        )}
      </div>

      <p className="mt-3 text-sm text-slate-700">{holding.why_it_fits}</p>
      <p className="mt-1 text-sm text-slate-600">{holding.trend_volatility_summary}</p>
      <p className="mt-1 text-xs text-slate-500">Allocation rationale: {holding.allocation_rationale}</p>
    </div>
  );
}

export function ModelPortfolioBuilderPage() {
  const { sectors } = useModelPortfolioSectors();
  const { data, loading, error, build } = useModelPortfolioBuilder();
  const { profile: savedProfile, loading: savedProfileLoading } = useSavedInvestorProfile();

  const [investmentAmount, setInvestmentAmount] = useState(10000);
  const [contributionFrequency, setContributionFrequency] = useState<ContributionFrequency>("lump_sum");
  const [timeHorizon, setTimeHorizon] = useState<TimeHorizon>("long");
  const [riskTolerance, setRiskTolerance] = useState<RiskTolerance>("moderate");
  const [returnExpectation, setReturnExpectation] = useState<ReturnExpectation>("balanced");
  const [liquidityTolerance, setLiquidityTolerance] = useState<LiquidityTolerance>("medium");
  const [preferredSectors, setPreferredSectors] = useState<string[]>([]);
  const [avoidSectors, setAvoidSectors] = useState<string[]>([]);
  const [capPreference, setCapPreference] = useState<CapPreference>("any");
  const [dividendPreference, setDividendPreference] = useState<DividendPreference>("any");
  const [notes, setNotes] = useState("");

  // Prefill from the org's saved profile (auto-saved by a prior build) once
  // it loads, so this doesn't need re-entering on every visit.
  useEffect(() => {
    if (!savedProfile) return;
    setInvestmentAmount(savedProfile.investment_amount);
    setContributionFrequency(savedProfile.contribution_frequency ?? "lump_sum");
    setTimeHorizon(savedProfile.time_horizon);
    setRiskTolerance(savedProfile.risk_tolerance);
    setReturnExpectation(savedProfile.return_expectation);
    setLiquidityTolerance(savedProfile.liquidity_tolerance ?? "medium");
    setPreferredSectors(savedProfile.preferred_sectors ?? []);
    setAvoidSectors(savedProfile.avoid_sectors ?? []);
    setCapPreference(savedProfile.cap_preference ?? "any");
    setDividendPreference(savedProfile.dividend_preference ?? "any");
    setNotes(savedProfile.notes ?? "");
  }, [savedProfile]);

  async function handleBuild() {
    await build({
      investment_amount: investmentAmount,
      contribution_frequency: contributionFrequency,
      time_horizon: timeHorizon,
      risk_tolerance: riskTolerance,
      return_expectation: returnExpectation,
      preferred_sectors: preferredSectors,
      avoid_sectors: avoidSectors,
      liquidity_tolerance: liquidityTolerance,
      cap_preference: capPreference,
      dividend_preference: dividendPreference,
      notes: notes.trim() || null,
    });
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold text-slate-900">Model Portfolio Builder</h1>
      <p className="text-sm text-slate-500">
        Answer a few questions and get a model portfolio built from this app's real, ingested price history —
        real allocation math and real trend/volatility/regime signals, narrated in plain English. This is not
        financial advice; see the disclaimer at the bottom of the results.
      </p>

      <Card title="Your Profile">
        {!savedProfileLoading && savedProfile && (
          <p className="mb-3 text-xs text-slate-400">
            Loaded your saved profile from {new Date(savedProfile.updated_at).toLocaleDateString()} — change anything
            below and building again updates it.
          </p>
        )}
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
              1. Investment amount
            </label>
            <div className="flex gap-2">
              <input
                type="number"
                min={1}
                className="w-full rounded-lg border border-slate-300 p-2 text-sm"
                value={investmentAmount}
                onChange={(e) => setInvestmentAmount(Number(e.target.value))}
              />
              <select
                className="rounded-lg border border-slate-300 p-2 text-sm"
                value={contributionFrequency}
                onChange={(e) => setContributionFrequency(e.target.value as ContributionFrequency)}
              >
                <option value="lump_sum">Lump-sum</option>
                <option value="monthly">Monthly</option>
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
              2. Time horizon
            </label>
            <select
              className="w-full rounded-lg border border-slate-300 p-2 text-sm"
              value={timeHorizon}
              onChange={(e) => setTimeHorizon(e.target.value as TimeHorizon)}
            >
              <option value="short">Short term</option>
              <option value="medium">Medium term</option>
              <option value="long">Long term</option>
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
              3. Risk tolerance
            </label>
            <select
              className="w-full rounded-lg border border-slate-300 p-2 text-sm"
              value={riskTolerance}
              onChange={(e) => setRiskTolerance(e.target.value as RiskTolerance)}
            >
              <option value="low">Low</option>
              <option value="moderate">Moderate</option>
              <option value="high">High</option>
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
              4. Return expectations
            </label>
            <select
              className="w-full rounded-lg border border-slate-300 p-2 text-sm"
              value={returnExpectation}
              onChange={(e) => setReturnExpectation(e.target.value as ReturnExpectation)}
            >
              <option value="conservative">Conservative</option>
              <option value="balanced">Balanced</option>
              <option value="aggressive">Aggressive</option>
            </select>
          </div>

          <div className="sm:col-span-2">
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
              5. Preferred sectors/themes (leave empty for no preference)
            </label>
            <div className="flex flex-wrap gap-2">
              {sectors.map((sector) => (
                <button
                  key={sector}
                  type="button"
                  onClick={() => setPreferredSectors((prev) => toggleInList(prev, sector))}
                  className={`rounded-full border px-3 py-1 text-xs font-medium ${
                    preferredSectors.includes(sector)
                      ? "border-brand-600 bg-brand-50 text-brand-700"
                      : "border-slate-300 text-slate-600"
                  }`}
                >
                  {sector}
                </button>
              ))}
              {sectors.length === 0 && <p className="text-sm text-slate-400">No sector-classified instruments yet.</p>}
            </div>
          </div>

          <div>
            <label htmlFor="cap-preference" className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
              Company size (real market cap)
            </label>
            <select
              id="cap-preference"
              className="w-full rounded-lg border border-slate-300 p-2 text-sm"
              value={capPreference}
              onChange={(e) => setCapPreference(e.target.value as CapPreference)}
            >
              <option value="any">No preference</option>
              <option value="blue_chip">Blue-chip / large-cap only</option>
              <option value="mid_cap">Mid-cap only</option>
              <option value="small_cap">Small-cap only</option>
            </select>
          </div>

          <div>
            <label htmlFor="dividend-preference" className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
              Dividend vs. growth (real dividend data)
            </label>
            <select
              id="dividend-preference"
              className="w-full rounded-lg border border-slate-300 p-2 text-sm"
              value={dividendPreference}
              onChange={(e) => setDividendPreference(e.target.value as DividendPreference)}
            >
              <option value="any">No preference</option>
              <option value="dividend">Prefer dividend-paying companies</option>
              <option value="growth">Prefer growth (non-dividend) companies</option>
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
              6. Liquidity / drawdown tolerance
            </label>
            <select
              className="w-full rounded-lg border border-slate-300 p-2 text-sm"
              value={liquidityTolerance}
              onChange={(e) => setLiquidityTolerance(e.target.value as LiquidityTolerance)}
            >
              <option value="low">Low — I need to access this money soon</option>
              <option value="medium">Medium</option>
              <option value="high">High — I can ride out drawdowns</option>
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
              7. Constraints (sectors to avoid)
            </label>
            <div className="flex flex-wrap gap-2">
              {sectors.map((sector) => (
                <button
                  key={sector}
                  type="button"
                  onClick={() => setAvoidSectors((prev) => toggleInList(prev, sector))}
                  className={`rounded-full border px-3 py-1 text-xs font-medium ${
                    avoidSectors.includes(sector)
                      ? "border-red-500 bg-red-50 text-red-700"
                      : "border-slate-300 text-slate-600"
                  }`}
                >
                  {sector}
                </button>
              ))}
            </div>
          </div>

          <div className="sm:col-span-2">
            <label className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate-500">
              Other notes (e.g. "prefer stable income", ethical preferences — descriptive context only, see the
              note below on what this system can and can't actually screen for)
            </label>
            <textarea
              className="w-full rounded-lg border border-slate-300 p-2 text-sm"
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
            />
          </div>
        </div>

        <div className="mt-4">
          <Button onClick={handleBuild} disabled={loading}>
            {loading ? "Building…" : "Build Model Portfolio"}
          </Button>
        </div>
        {error && <ErrorBanner message={error.message} />}
      </Card>

      {loading && <Spinner />}

      {data && (
        <>
          <Card title="Portfolio Summary">
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
              <StatTile label="Holdings" value={String(data.holdings.length)} />
              <StatTile
                label="Expected Return (historical, annualized)"
                value={data.expected_return !== null ? formatPct(data.expected_return) : "—"}
              />
              <StatTile
                label="Expected Volatility (annualized)"
                value={data.expected_volatility !== null ? formatPct(data.expected_volatility) : "—"}
              />
            </div>
            {data.universe_notes.length > 0 && (
              <ul className="mt-3 list-disc space-y-1 pl-5 text-xs text-slate-500">
                {data.universe_notes.map((note, i) => (
                  <li key={i}>{note}</li>
                ))}
              </ul>
            )}
          </Card>

          <Card title="Holdings">
            <div className="space-y-3">
              {data.holdings.map((holding) => (
                <HoldingCard key={holding.symbol} holding={holding} />
              ))}
            </div>
          </Card>

          {data.unsupported_preferences.length > 0 && (
            <Card title="What this system can't do (yet)">
              {data.unsupported_preferences.map((note, i) => (
                <p key={i} className="text-sm text-slate-600">
                  {note}
                </p>
              ))}
            </Card>
          )}

          <p className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
            {data.disclaimer}
          </p>
        </>
      )}
    </div>
  );
}
