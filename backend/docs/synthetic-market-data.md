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
