# Synthetic India market-data pilot

This is a deterministic, fictional dataset generator for isolated development and automated tests. It does not call TrueData, Yahoo Finance, or any other external market-data service, and the export script does not connect to or modify a database.

## Generate the 20-company pilot

From the backend directory:

```bash
python scripts/generate_synthetic_pilot.py --count 20 --seed 20261228 --output data/synthetic-pilot.json
```

The dataset contains fictional `NXQ...` tickers, five years of NSE-calendar trading sessions, OHLCV and adjusted-close fields, annual and quarterly consolidated financial statements, derived ratios, scenario labels, and illustrative corporate-action events. These are synthetic examples, not real exchange listings or financial disclosures.

## Use the synthetic EOD adapter

The existing provider selector uses `EOD_PROVIDER`. In a disposable development environment only:

```dotenv
ENV=development
MARKET=IN
EOD_PROVIDER=synthetic
SYNTHETIC_DATA_ENABLED=true
```

The backend refuses the synthetic provider in production and requires the explicit opt-in. It does not fall back to synthetic data when another provider fails. The application profile exposes `simulated_data`, and authenticated application pages display a persistent **SIMULATED DATA** banner.

Do not point this configuration at a production database. The existing `instruments` and `price_history` tables are shared market-level records. The export script is safe to run anywhere because it is file-only; database ingestion must be performed only after a separate development database has been provisioned and verified.

## Provider modes

- `synthetic`: implemented for development; requires `SYNTHETIC_DATA_ENABLED=true`.
- `truedata_sandbox`: not yet implemented; must not be selected until sandbox credentials and contract details are verified.
- `live`: not yet implemented as a generic provider; must not be selected without a licensed provider adapter and verified permissions.

An unknown/unavailable provider raises an explicit error. There is no silent fallback.

## Pilot limitations (intentional)

- The existing EOD contract and `price_history` model store OHLCV, not adjusted close or source provenance. The generator emits adjusted close, but it is not persisted into the existing schema.
- Synthetic company master, statements, ratios, and corporate-action records are currently generated as a standalone dataset; they are not yet persisted into new database tables or wired into a complete fundamental screener.
- Corporate-action examples are generated for test scenarios; portfolio share/cost-basis processing is not yet implemented.
- The current portfolio model uses real customer trade/account tables. Do not create synthetic portfolio trades in a shared database.
- The pilot must pass tests and be reviewed before expanding to 500 companies or adding persistence/migrations.


## Authenticated synthetic factor backtest

The development-only API exposes:

`GET /market/simulated/factor-backtest`

Required query parameters: `start`, `end` (inclusive ISO dates). Optional parameters include `company_count` (20–100), `top_n`, `rebalance_months` (1, 3, 6, or 12), transaction-cost basis points, slippage basis points, and a trailing median daily traded-value liquidity floor. Factor emphasis can be set with `value_weight`, `quality_weight`, `growth_weight`, `financial_strength_weight`, and `cash_generation_weight` (each 0–100; all-zero weights are rejected). Defaults are equal weights. The API normalizes the supplied values to sum to one and returns the normalized configuration and `factor_weight_schema_version=1` with each result.

The endpoint requires an authenticated workspace, the explicit synthetic feature flag, and a non-staging/non-production environment. It is read-only and computes results in memory.

Methodology safeguards:
- Annual statements become eligible only from 31 March after the fiscal year-end (a 90-day reporting-lag approximation).
- Factor percentiles are recalculated cross-sectionally from information available at each rebalance; the overall score applies the versioned, normalized factor weights only to available factor groups (at least three groups are required).
- Portfolio weights are set at the rebalance close; returns begin on the next market session.
- The benchmark is the equal-weight eligible synthetic universe, reset on the same rebalance dates.
- Transaction costs and slippage are charged on one-way traded notional; trailing median traded value can constrain liquidity.
- Adjusted close is used as a simplified corporate-action/total-return proxy. If a held security stops producing bars, it is conservatively marked to zero rather than silently removed.
- Output includes CAGR, volatility, Sharpe, Sortino, maximum drawdown, win rate, profit factor, turnover and estimated costs.

These controls reduce common backtest errors but do not make the generated dataset representative of real markets. The fixed synthetic universe, simplified filing dates, adjusted-price model and delisting treatment are research-engine test fixtures only. Results must not be marketed as evidence of predictive performance or investment recommendations.


## Versioned factor weights

Schema version 1 supports five factor groups: value, quality, growth, financial strength, and cash generation. Each group is independently percentile-scored; its configured weight is applied only when that group has valid observations for a company, and available weights are renormalized for that company. A zero-weight group does not contribute to the overall score. The default configuration assigns equal weights. Every backtest response records the schema version and normalized weights so results can be reproduced.

Changing factor definitions or score semantics requires a new schema version rather than silently changing version 1. Weight tuning against the same evaluation period can overfit; use a separate development period, then lock the configuration before out-of-sample evaluation. The synthetic engine is a software test fixture, not a source of real-market parameter calibration.
