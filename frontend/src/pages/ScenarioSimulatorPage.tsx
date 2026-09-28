import { useMemo, useState } from "react";
import { AccountSelector } from "../components/portfolio/AccountSelector";
import { Card } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { StatTile } from "../components/ui/StatTile";
import { Spinner } from "../components/ui/Spinner";
import { ErrorBanner } from "../components/ui/ErrorBanner";
import { Table } from "../components/ui/Table";
import { useAccounts, usePositions } from "../hooks/usePortfolio";
import { usePortfolioData } from "../hooks/usePortfolioData";
import { useSectorRotationForecast, useStressForecast } from "../hooks/usePredictive";

// A synthetic key, never a real symbol, standing in for the portfolio's own
// real equal-weighted "market" factor (see app.market_data.portfolio_series
// — there's no external index feed, so this is the honest, real proxy the
// rest of this app already uses). Reuses the existing single-symbol stress
// endpoint unchanged: treating this series as the "shock symbol" and
// propagating it via the same real covariance-sensitivity math *is* a real
// market-wide shock, not an approximation.
const MARKET_SHOCK_KEY = "__MARKET__";

export function ScenarioSimulatorPage() {
  const { accounts } = useAccounts();
  const [accountId, setAccountId] = useState<number | null>(null);
  const { positions, loading, error } = usePositions(accountId ?? undefined);
  const [shockPercent, setShockPercent] = useState(-10);

  const scenario = useMemo(() => {
    const rows = positions.map((position) => {
      const baseValue = position.quantity * position.avg_cost;
      const shockedValue = baseValue * (1 + shockPercent / 100);
      return {
        symbol: position.instrument.symbol,
        baseValue,
        shockedValue,
        change: shockedValue - baseValue,
      };
    });
    const baseTotal = rows.reduce((sum, r) => sum + r.baseValue, 0);
    const shockedTotal = rows.reduce((sum, r) => sum + r.shockedValue, 0);
    return { rows, baseTotal, shockedTotal };
  }, [positions, shockPercent]);

  const { portfolioData, loading: portfolioLoading } = usePortfolioData(accountId);
  const hasRealData = (portfolioData?.symbols.length ?? 0) > 0;

  const macroShock = useStressForecast();
  const [macroShockPct, setMacroShockPct] = useState(-0.10);

  async function handleMacroShock() {
    if (!portfolioData) return;
    await macroShock.compute({
      returns_by_symbol: { ...portfolioData.returns_by_symbol, [MARKET_SHOCK_KEY]: portfolioData.factor_returns.market },
      weights: portfolioData.weights,
      shock_symbol: MARKET_SHOCK_KEY,
      shock_pct: macroShockPct,
    });
  }

  const macroImpactRows = Object.entries(macroShock.data?.stress_propagation.position_impacts ?? {})
    .filter(([symbol]) => symbol !== MARKET_SHOCK_KEY)
    .map(([symbol, impact]) => ({ symbol, impact }));

  const heldSectors = useMemo(
    () => [...new Set(Object.values(portfolioData?.sector_by_symbol ?? {}))].sort(),
    [portfolioData],
  );
  const sectorRotation = useSectorRotationForecast();
  const [shockSector, setShockSector] = useState<string | null>(null);
  const [sectorShockPct, setSectorShockPct] = useState(-0.10);
  const activeSector = shockSector ?? heldSectors[0] ?? null;

  async function handleSectorRotation() {
    if (!portfolioData || !activeSector) return;
    await sectorRotation.compute({
      returns_by_symbol: portfolioData.returns_by_symbol,
      weights: portfolioData.weights,
      sector_by_symbol: portfolioData.sector_by_symbol,
      shock_sector: activeSector,
      shock_pct: sectorShockPct,
    });
  }

  const sectorImpactRows = Object.entries(sectorRotation.data?.sector_impacts ?? {}).map(([sector, impact]) => ({
    sector,
    impact,
  }));
  const sectorPositionRows = Object.entries(sectorRotation.data?.position_impacts ?? {}).map(([symbol, impact]) => ({
    symbol,
    impact,
  }));

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold text-slate-900">Scenario Simulator</h1>
        <AccountSelector accounts={accounts} selectedId={accountId} onChange={setAccountId} />
      </div>

      <Card title="Uniform Shock">
        <p className="mb-2 text-sm text-slate-500">
          Apply the same price shock across every held position — a quick, purely arithmetic sanity check, not a
          real covariance-based simulation.
        </p>
        <input
          type="range"
          min={-50}
          max={50}
          value={shockPercent}
          onChange={(e) => setShockPercent(Number(e.target.value))}
          className="w-full"
        />
        <p className="text-sm font-medium text-slate-700">{shockPercent}% shock</p>
      </Card>

      {error && <ErrorBanner message={error.message} />}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <StatTile
          label="Current Value"
          value={scenario.baseTotal.toLocaleString(undefined, { maximumFractionDigits: 2 })}
        />
        <StatTile
          label="Shocked Value"
          value={scenario.shockedTotal.toLocaleString(undefined, { maximumFractionDigits: 2 })}
        />
        <StatTile
          label="Estimated Impact"
          value={(scenario.shockedTotal - scenario.baseTotal).toLocaleString(undefined, {
            maximumFractionDigits: 2,
          })}
        />
      </div>

      <Card title="Per-Position Impact (Uniform Shock)">
        {loading ? (
          <Spinner />
        ) : (
          <Table
            rows={scenario.rows}
            rowKey={(row) => row.symbol}
            columns={[
              { key: "symbol", header: "Symbol", render: (r) => r.symbol },
              { key: "base", header: "Current Value", render: (r) => r.baseValue.toFixed(2) },
              { key: "shocked", header: "Shocked Value", render: (r) => r.shockedValue.toFixed(2) },
              { key: "change", header: "Change", render: (r) => r.change.toFixed(2) },
            ]}
          />
        )}
      </Card>

      <Card title="Macro Shock">
        <p className="mb-3 text-sm text-slate-500">
          Shocks your portfolio's own real, equal-weighted return factor (there's no external index feed, so this
          is a real market-wide proxy built from your actual holdings, not a fabricated S&amp;P 500 series) and
          propagates it to every position by its real historical covariance with that factor.
        </p>
        {accountId === null ? (
          <p className="text-sm text-slate-400">Select an account above to run a macro shock on its real holdings.</p>
        ) : portfolioLoading ? (
          <p className="text-sm text-slate-400">Loading real price history…</p>
        ) : !hasRealData ? (
          <p className="text-sm text-slate-400">
            No held symbol has at least {portfolioData?.min_history_length ?? 35} days of real ingested price
            history yet.
          </p>
        ) : (
          <div className="flex flex-wrap items-end gap-3">
            <label className="text-xs text-slate-500">
              Shock % (e.g. -0.10 for -10%)
              <input
                type="number"
                step="0.01"
                className="mt-1 block w-32 rounded-lg border border-slate-300 px-3 py-2 text-sm"
                value={macroShockPct}
                onChange={(e) => setMacroShockPct(Number(e.target.value))}
              />
            </label>
            <Button onClick={handleMacroShock} disabled={macroShock.loading}>
              {macroShock.loading ? "Simulating…" : "Run Macro Shock"}
            </Button>
          </div>
        )}
        {macroShock.error && <ErrorBanner message={macroShock.error.message} />}
        {macroShock.data && (
          <>
            <div className="mt-4">
              <StatTile
                label="Portfolio Impact"
                value={`${(macroShock.data.stress_propagation.portfolio_impact_pct * 100).toFixed(2)}%`}
                hint={`If the market moves ${(macroShockPct * 100).toFixed(0)}%`}
              />
            </div>
            <Table
              rows={macroImpactRows}
              rowKey={(row) => row.symbol}
              columns={[
                { key: "symbol", header: "Symbol", render: (r) => r.symbol },
                { key: "impact", header: "Implied Impact", render: (r) => `${(r.impact * 100).toFixed(2)}%` },
              ]}
            />
          </>
        )}
      </Card>

      <Card title="Sector Rotation">
        <p className="mb-3 text-sm text-slate-500">
          Shocks a real basket of your held symbols in one sector (see the Guidance page's "Sector/Theme
          Filtering" section for how sectors are classified) and propagates it to every position — including
          symbols outside that sector that have historically moved with it, capturing rotation spillover a
          single-symbol shock can't.
        </p>
        {accountId === null ? (
          <p className="text-sm text-slate-400">Select an account above to run a sector rotation on its real holdings.</p>
        ) : portfolioLoading ? (
          <p className="text-sm text-slate-400">Loading real price history…</p>
        ) : heldSectors.length === 0 ? (
          <p className="text-sm text-slate-400">
            None of your held symbols with enough price history have a real sector classification yet.
          </p>
        ) : (
          <div className="flex flex-wrap items-end gap-3">
            <label className="text-xs text-slate-500">
              Sector to shock
              <select
                className="mt-1 block w-48 rounded-lg border border-slate-300 px-3 py-2 text-sm"
                value={activeSector ?? ""}
                onChange={(e) => setShockSector(e.target.value)}
              >
                {heldSectors.map((sector) => (
                  <option key={sector} value={sector}>
                    {sector}
                  </option>
                ))}
              </select>
            </label>
            <label className="text-xs text-slate-500">
              Shock % (e.g. -0.10 for -10%)
              <input
                type="number"
                step="0.01"
                className="mt-1 block w-32 rounded-lg border border-slate-300 px-3 py-2 text-sm"
                value={sectorShockPct}
                onChange={(e) => setSectorShockPct(Number(e.target.value))}
              />
            </label>
            <Button onClick={handleSectorRotation} disabled={sectorRotation.loading}>
              {sectorRotation.loading ? "Simulating…" : "Run Sector Rotation"}
            </Button>
          </div>
        )}
        {sectorRotation.error && <ErrorBanner message={sectorRotation.error.message} />}
        {sectorRotation.data && (
          <>
            <div className="mt-4">
              <StatTile
                label="Portfolio Impact"
                value={`${(sectorRotation.data.portfolio_impact_pct * 100).toFixed(2)}%`}
                hint={`If ${sectorRotation.data.shock_sector} moves ${(sectorRotation.data.shock_pct * 100).toFixed(0)}%`}
              />
            </div>
            <div className="mt-3">
              <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">By Sector</h3>
              <Table
                rows={sectorImpactRows}
                rowKey={(row) => row.sector}
                columns={[
                  { key: "sector", header: "Sector", render: (r) => r.sector },
                  { key: "impact", header: "Implied Impact", render: (r) => `${(r.impact * 100).toFixed(2)}%` },
                ]}
              />
            </div>
            <div className="mt-3">
              <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">By Position</h3>
              <Table
                rows={sectorPositionRows}
                rowKey={(row) => row.symbol}
                columns={[
                  { key: "symbol", header: "Symbol", render: (r) => r.symbol },
                  { key: "impact", header: "Implied Impact", render: (r) => `${(r.impact * 100).toFixed(2)}%` },
                ]}
              />
            </div>
          </>
        )}
      </Card>
    </div>
  );
}
