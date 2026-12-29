# Nextiquity / StockNova — Product Completion & Commercial Readiness Programme

**Status date:** 2026-12-26  
**Repository:** `Gopik11/Stockopedia`  
**Markets:** US (StockNova) and India (StockNova India)  
**Purpose:** One integrated delivery programme. This document is an evidence-led baseline, not a claim that any phase is complete.

## Product outcome

Deliver a dependable, secure, commercially supportable dual-market investment research and portfolio platform. A feature is complete only when its backend, frontend, data dependencies, permissions, market-specific behaviour, operational monitoring, user documentation and automated tests agree.

## Release principles

1. No production change without an approved deployment window and a verified recovery plan.
2. No user-facing price, performance, tax, forecast or AI statement may imply precision or freshness that the underlying data does not support.
3. US and India are separately assessed products sharing a codebase, not assumed to be interchangeable deployments.
4. Market/legal restrictions override subscription entitlements.
5. Do not enable a feature just because a route or page exists. It must have a supported data source, correct calculations, access controls, tests and clear limitations.
6. No commercial launch without licensed data rights, off-host encrypted backups, tested recovery, security review, performance testing, support procedures and customer-facing legal/compliance review.

## Evidence-based baseline (initial repository inspection)

### Existing foundations

- FastAPI backend and React/Vite frontend.
- Separate market profiles, currency, locale, timezone, exchange calendars, fiscal-year start and feature gates.
- Auth includes password hashing, access/refresh tokens, refresh rotation, password tokens and login rate limiting.
- Organization-level subscriptions/entitlements, roles, seat/account limits and feature flags.
- Portfolio accounts, trades, positions, watchlists, analytics, tax, alerts, AI/research, forecasting, reporting, broker and optimization modules.
- A substantial automated test suite exists across backend and frontend.
- US and India are isolated as separate deployments/databases; India staging has resource caps.
- Database migrations exist through migration 0031 at the time of inspection.

### Known constraints / blockers found in code

1. **India production EOD provider is not yet implemented.** The India market profile names `nse_bse_eod` as its provider, but the provider registry currently contains only `yahoo` and `yahoo_india`. The latter is explicitly test-only and rejected in production. Since application startup resolves the provider, India production cannot be considered launch-ready until a licensed/authorized provider adapter is implemented, tested and configured.
2. **India research is deliberately disabled.** The market profile disables research, broker import, mutual funds and CAS import. Keep this restriction until legal/compliance review and appropriate registrations/partners/data integrations exist. Do not simply switch the flags on.
3. **Billing is not fully automated.** The public billing API lists plans; the billing router documents Stripe/webhook integration as deferred. Commercial subscription lifecycle, payment collection, refunds, tax invoices and webhook reconciliation remain to be designed and tested.
4. **Data licensing is a release gate.** The code uses Yahoo-derived EOD data for the US and test-only Yahoo India data for staging. Confirm contractual rights for display, storage, derived analytics and redistribution before paid use.
5. **Some real-time/AI functionality has mock or deterministic fallbacks.** The backend README documents mock streaming and synthetic factor returns; AI narrative stabilization notes that some flows use deterministic fallback. Each page must disclose whether it is live, delayed, EOD, simulated or model-generated.
6. **Broker integrations need a current end-to-end audit.** Existing code includes Alpaca client and credential encryption modules, but supported brokers, persistence, token lifecycle, sync idempotency, error handling and per-market availability must be verified against current implementation and tests.
7. **Tax calculations are high-risk.** US and India tax regimes must be independently validated by qualified tax specialists against representative transactions, corporate actions, lots, fees, FX, fiscal years and statutory changes. Test existence alone is not professional validation.
8. **Operational recovery is incomplete.** Local encrypted backups and isolated unencrypted restore tests exist. Independent encrypted restore/tamper tests and off-host replication/DR are still required. The deployment recovery checkpoint is not a substitute for a tested database restore or a safe schema rollback plan.
9. **Monitoring currently has open US outage alerts (#110 and #111).** These must be closed only by fresh successful checks, not by editing/closing the issues manually.
10. **Documentation drift needs review.** The backend README contains older descriptions of broker credential storage and mock/real boundaries. Reconcile documentation against current code before launch.

## Delivery phases and exit criteria

### Phase 0 — Stabilize and establish trustworthy environments

Scope:
- Complete PR #112 review and CI; validate Redis authentication, environment isolation, Compose preflight, health gates and recovery checkpoints.
- Resolve the US backend startup failure using read-only diagnostics first; preserve India staging.
- Verify actual environment identity, ports, compose project names, Redis auth, database connectivity, migrations and frontend/backend health independently for each market.
- Confirm deployment serialization, runner permissions, secret handling, failure behaviour and log redaction.
- Complete encrypted backup verification: HMAC verification of stored ciphertext/sidecar, tamper rejection, decrypt, isolated PostgreSQL restore and record-level/app-level smoke test.
- Add a tested restore runbook and documented RPO/RTO targets.

Exit criteria:
- US and India pass their own health and smoke checks.
- No unresolved P0 infra alerts.
- Successful encrypted restore in isolated databases for both markets.
- No secret values in logs, artifacts or repository.
- Deployment and recovery procedures reviewed; no unapproved production actions.

### Phase 1 — Product inventory and feature contract

For every route/page/API/job, record:
- User persona and job-to-be-done.
- Market availability and plan/role access.
- Backend endpoint, data source, update frequency and freshness timestamp.
- Calculation methodology, units/currency/timezone and limitations.
- Empty/error/loading states and accessibility.
- Automated test coverage and manual acceptance script.
- External vendor, licensing, cost and operational dependencies.

Deliver a US/India feature matrix with statuses: working & verified; working but unverified; partial; demo/mock; blocked by vendor/legal; not implemented; retired.

Exit criteria:
- Every visible navigation item and API capability has an owner, contract and test plan.
- No mock/demo data is presented as production live data.

### Phase 2 — Core user journeys

Prioritize:
1. Registration, login, password reset, session refresh/revocation, org/workspace selection.
2. Onboarding and market/account setup.
3. Market overview, symbol search, instrument/company details and price history.
4. Watchlists and alerts.
5. Portfolio account creation, CSV import, trade entry/edit/delete, positions and transaction ledger.
6. Dashboard, holdings valuation, cash/FX and performance.
7. User account, entitlements, plan limits and upgrade flows.

Exit criteria:
- Complete end-to-end tests for new user, returning user, expired session, multi-org user, Mini/Lab entitlement, empty portfolio, populated portfolio, CSV import failure/retry and market-specific symbol.
- No cross-tenant data access; no hidden route/API bypass of UI restrictions.
- Data freshness and missing-data states are explicit.

### Phase 3 — Analytics, tax and intelligence quality

Audit and validate:
- Returns, benchmark comparison, volatility, drawdown, correlation, attribution, factor exposures and portfolio health.
- Scenario/stress testing and optimization assumptions/constraints.
- Tax-lot accounting, realized/unrealized gains, corporate actions, wash-sale handling (US), India capital-gains regimes, dividends, fees, FX and financial-year boundaries.
- AI summaries, focus analysis, weekly reports, holdings analysis, alerts and explanations: grounded inputs, citations/provenance where applicable, uncertainty, deterministic fallback and non-advisory language.
- Forecasts/signals: out-of-sample walk-forward validation, leakage checks, benchmark comparison, calibration, survivorship/look-ahead bias and drift monitoring.

Exit criteria:
- Independent calculation fixtures and reconciliation against trusted reference calculations.
- Qualified review of tax outputs and legal positioning.
- No fabricated values; AI cannot silently invent missing data or turn analytics into personalized investment advice.
- Model quality documented with limitations and monitoring thresholds.

### Phase 4 — Market-specific completion

**United States**
- Confirm licensed market data, exchange calendar, corporate actions, symbol changes/delistings, dividends, FX, broker support and tax treatment.
- Validate Alpaca connection/sync and account mapping; document unsupported broker workflows.
- Validate market hours, holidays, daylight-saving transitions, EOD freshness and delayed/live labels.

**India**
- Implement and contract a licensed NSE/BSE EOD provider with explicit redistribution rights; validate NSE/BSE listing identity and history quality.
- Validate IST trading hours, NSE/BSE holidays/special sessions, symbol suffixes, ISIN, corporate actions, INR formatting and FY April–March.
- Complete India tax calculations with qualified review.
- Keep research recommendations, broker imports, mutual funds/SIP and CAS import disabled until legal and vendor prerequisites are satisfied; build these as separate approved workstreams.

Exit criteria:
- Each market independently passes full regression and data reconciliation.
- No cross-market currency, symbol, calendar, data, database or entitlement leakage.
- Every market-only feature is accurately labelled and gated.

### Phase 5 — Commercial operations and security

Scope:
- Subscription lifecycle, payment provider, webhook signature/replay/idempotency, refunds, invoices, taxes, dunning, grace periods and cancellations.
- Privacy/data retention/export/deletion, consent, audit logs, incident response, support tooling and admin least privilege.
- Threat model, dependency/container scanning, SAST/DAST, penetration test, secrets rotation, encryption at rest/in transit, rate limits, abuse controls and tenant isolation.
- Load/soak tests, database indexes/query plans, cache strategy, background-job concurrency, queue/retry/dead-letter handling and observability.
- Off-host encrypted backups, geographically separate storage, immutable retention, restore drills, RPO/RTO, disaster-recovery runbook.
- Terms, privacy, risk disclosures, data-provider terms, broker agreements and jurisdiction-specific regulatory review.

Exit criteria:
- External security findings triaged and critical/high findings resolved or formally accepted.
- Tested payment and entitlement lifecycle.
- Load targets met with headroom.
- Off-host recovery proven within agreed RPO/RTO.
- Support and incident processes operational.

### Phase 6 — UAT, release and controlled launch

- Freeze feature scope; release candidate and versioned migration plan.
- Full regression on both markets and supported browsers/devices.
- UAT with representative US and India users, including accessibility and usability feedback.
- Data reconciliation, account migration, restore drill and rollback rehearsal.
- Staged launch with feature flags, cohort limits, monitoring, support coverage and explicit go/no-go review.
- Post-launch defect triage and release cadence.

Exit criteria:
- Signed acceptance for each market.
- No open P0/P1 defects; P2 issues have owners and mitigations.
- All legal, vendor, security, DR, performance and support gates passed.
- Explicit release approval.

## Initial feature inventory to execute

| Domain | Initial status | Required review |
|---|---|---|
| Authentication / sessions | Implemented; automated tests exist | End-to-end security and recovery |
| Multi-tenancy / org roles | Implemented; tests exist | Adversarial isolation and admin matrix |
| Plans / entitlements | Implemented; manual provisioning | Full billing lifecycle |
| Market profiles / calendars | Implemented | Current holiday and DST accuracy |
| US EOD data | Yahoo adapter exists | Data rights, freshness and reliability |
| India EOD data | Test-only Yahoo adapter; licensed provider absent | P0 commercial blocker |
| Portfolio / trades / CSV | Implemented | Ledger reconciliation and edge cases |
| Watchlists / alerts | Implemented | End-to-end notifications and delivery |
| Analytics / optimization | Broad implementation | Independent numeric validation |
| Tax US / India | Separate code paths and tests | Specialist validation |
| AI / forecasts / signals | Broad implementation; some fallback/synthetic paths | Provenance, model validation and disclosure |
| Broker integrations | Alpaca implementation present | Full lifecycle/security and market scope |
| Reports / exports | Implemented | Accuracy, permissions and rendering |
| Frontend / UX | Many routes and components | Journey, accessibility, responsive and error-state audit |
| Backups / DR | Local encrypted backup workflow | Encrypted restore, tamper test, off-host DR |
| Monitoring / operations | Uptime workflow and alerts | Resolve live outage and test incident workflow |

## Working method and status reporting

- Work in small, reviewable branches/PRs by coherent workstream; do not overload the infrastructure PR with unrelated product changes.
- Every PR must include tests, migration impact, market impact, security impact, operational notes and rollback/recovery notes.
- Report only verified outcomes. Distinguish code review, CI, staging tests and production verification.
- No production deployment, merge, data migration, credential rotation, vendor purchase or paid infrastructure change without explicit approval.
- Reassess priorities after every phase gate; P0 reliability/security/data correctness precede new features.
