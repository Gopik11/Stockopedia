# Phase 1 — Frontend route inventory (seed)

**Status:** Initial route catalogue only; not a feature-completion assessment.  
**Source inspected:** `frontend/src/router.tsx` on `main` at the time this file was created.  
**Purpose:** Establish the visible route surface for the Phase 1 US/India feature-contract review.

## Interpretation rules

- A route existing in React Router does **not** prove that its page works end-to-end, is linked in navigation, is available in both markets, or is enabled for every plan.
- Authentication wrappers below describe the router boundary only. Backend authorization, tenant isolation, market gates and entitlements still require separate verification.
- Data provider, freshness, calculation, licensing, accessibility, loading/error states and automated acceptance status are **not yet verified** by this catalogue.
- Do not use this document as a launch-readiness sign-off.

## Public and account routes

| Route | Page/component | Router boundary | Review status |
|---|---|---|---|
| `/` | RootRoute | PublicLayout | To verify |
| `/pricing` | PricingPage | PublicLayout | To verify |
| `/legal/terms` | TermsPage | PublicLayout | Legal review required |
| `/legal/privacy` | PrivacyPage | PublicLayout | Legal/privacy review required |
| `/login` | LoginPage | Public | To verify |
| `/register` | RegisterPage | Public | To verify |
| `/set-password` | SetPasswordPage | Public | To verify |
| `/account` | AccountPage | ProtectedRoute + PlatformLayout | To verify |
| `/platform` | PlatformPage | PlatformProtectedRoute + PlatformLayout | To verify |

## Authenticated product routes

All routes in this table are nested under `ProtectedRoute` and `AppLayout` in the inspected router. This is not a substitute for API-level permission testing.

| Route | Page/component | Initial review focus |
|---|---|---|
| `/upgrade` | UpgradePage | Plan catalogue, entitlement lifecycle, payment status |
| `/dashboard` | DailyIntelligenceLandingPage | Source timestamps, empty states, market-specific content |
| `/classic-dashboard` | DashboardPage | Portfolio values, currency and calculation reconciliation |
| `/holdings` | HoldingsPage | Trade ledger, positions, cash, account actions and tenant isolation |
| `/watchlist` | WatchlistPage | Symbol identity, quotes, freshness and alerts |
| `/tax` | TaxPage | Market tax regime, lots, corporate actions and specialist validation |
| `/stock/:symbol` | StockDetailPage | Instrument identity, fundamentals, price history and provenance |
| `/market` | MarketOverviewPage | Exchange session, benchmark, EOD/live labels and provider health |
| `/analytics` | AnalyticsPage | Numeric reconciliation, units and missing-data handling |
| `/scenarios` | ScenarioSimulatorPage | Scenario assumptions and limitations |
| `/ai` | AiConsolePage | Grounding, privacy, uncertainty and non-advisory language |
| `/factors` | FactorModelPage | Factor definitions, source series and benchmark correctness |
| `/attribution` | AttributionPage | Contribution arithmetic and reconciliation |
| `/optimize` | OptimizationPage | Constraints, assumptions, suitability boundaries |
| `/alerts` | AlertsHealthPage | Trigger correctness, delivery and deduplication |
| `/daily-briefing` | DailyBriefingPage | Source timestamps, narrative grounding and fallback |
| `/live-market` | LiveMarketPage | Live versus simulated/delayed data disclosure |
| `/broker-sync` | BrokerSyncPage | Broker availability, credential lifecycle and sync idempotency |
| `/risk-monitor` | LiveRiskMonitorPage | Real versus simulated streams and risk methodology |
| `/ai-live-monitor` | AiLiveMonitorPage | AI status, provenance and stale-data behaviour |
| `/predict/volatility` | VolatilityForecastPage | Model validation, horizon and uncertainty |
| `/predict/regime` | RegimeDetectionPage | Regime methodology and historical stability |
| `/predict/factors` | FactorForecastPage | Factor inputs, point-in-time correctness and validation |
| `/predict/stress` | CorrelationStressPage | Stress assumptions and correlation limitations |
| `/predict/signals` | MLSignalsPage | Calibration, leakage, out-of-sample evidence |
| `/predict/portfolio-risk` | PredictivePortfolioRiskPage | Portfolio-level risk assumptions and horizon |
| `/predict/insights` | AIPredictiveInsightsPage | Evidence links, uncertainty and narrative controls |
| `/daily-intelligence` | DailyIntelligencePage | Price-history requirements and per-account scope |
| `/signal-intelligence` | SignalIntelligencePage | Signal provenance, freshness and historical outcomes |
| `/weekly-report` | WeeklyReportPage | Data cut-off, calculations and report reproducibility |
| `/portfolio-optimization` | PortfolioOptimizationPage | Constraints, fees, turnover and risk |
| `/model-portfolio` | ModelPortfolioBuilderPage | Model assumptions, rebalance and suitability boundaries |
| `/guide` | GuidancePage | Accuracy and consistency with product behaviour |
| `/benchmark` | BenchmarkComparisonPage | Benchmark source, currency and date alignment |
| `/stock-signals` | StockSignalsPage | Market gate, signal validation and disclosures |
| `/hidden-gems` | HiddenGemsPage | Universe completeness, selection bias and disclosures |
| `/langgraph-analysis` | LangGraphAnalysisPage | Feature gate, grounded facts and deterministic fallback |

## Required next pass

For every route above, add evidence for:

1. Navigation entry and intended user job/persona.
2. US/India availability, market gate, plan entitlement and role requirements.
3. Backend endpoint(s), background jobs and authorization dependencies.
4. Data provider, contractual rights, update frequency, source timestamp and stale-data behaviour.
5. Calculation/model methodology, currency, units, exchange calendar and limitations.
6. Loading, empty, error, degraded-provider and accessibility behaviour.
7. Automated test references and a repeatable manual acceptance script.
8. Status: verified; implemented but unverified; partial; demo/mock; blocked by vendor/legal; not implemented; or retired.

## Known market-level constraints to preserve during the inventory

- India research recommendations remain disabled pending a legally approved SEBI pathway. Do not change the market feature flag as part of inventory work.
- India production EOD data remains blocked until a licensed/authorized provider with the required display, storage and redistribution rights is contracted and integrated.
- A test/demo feed must never be represented as production live data.
- Market-level restrictions take precedence over subscription entitlements.

## Exit condition

This seed is complete only as a list of routes. Phase 1 is **not complete** until every route has the full feature contract above, the corresponding API/job surface is inventoried, and the US/India feature matrix has been reviewed against code, tests and runtime evidence.
