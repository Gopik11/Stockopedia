# StockNova Backend

FastAPI + SQLAlchemy + PostgreSQL + Redis backend for the portfolio intelligence platform.

## 1. Architecture Overview

**Service boundaries** (each is a self-contained package under `app/`, with its own `schemas.py`, `service.py`/`crud.py`, and `router.py`):

- `portfolio` — accounts, positions, trades, CSV ingestion. Owns the transactional data. `holdings.py` enriches positions with real market data for the Holdings page (see the design note below).
- `market_data` — external price/FX/sector lookups, Redis-cached. Read-through cache in front of a pluggable provider.
- `analytics` — pure, stateless calculations (volatility, drawdown, correlation, **factor exposure, attribution, optimization, health score**) over data passed in the request body. No DB access — it operates on numbers the caller supplies (typically fetched from `portfolio` + `market_data` by the client or a future orchestration layer).
- `alerts` — concentration/drawdown/correlation-spike/factor-drift checks and a 0–100 health score, built from the same primitives as `analytics`. Also stateless.
- `ai` — builds a context object from `portfolio` data and produces a natural-language summary, plus a rule-based **daily briefing** that synthesizes risk/factor/attribution/optimization figures supplied by the caller. Both text generators are deterministic, rule-based implementations today; they're isolated behind small `generate_*()` functions so a real LLM call can replace them later without touching the routers.
- `core` — settings, logging, exception types/handlers shared by all services. `config.py`'s `Settings` refuses to construct at all (`ValueError` at startup) if `ENV=production` and `JWT_SECRET_KEY`/`BROKER_ENCRYPTION_KEY` are still their checked-in development defaults — both defaults are public (committed in this repo's own source), so that combination is a real, not theoretical, security hole. Development and test environments (the default `ENV`) are unaffected — see `tests/test_config.py`.
- `db` — SQLAlchemy engine/session/Base and the ORM models (`Account`, `Instrument`, `Position`, `Trade`, `PriceHistory`).
- `utils` — CSV parsing and shared validators.

**Holdings design notes — `GET /portfolio/positions/summary`:** the Holdings page originally showed only symbol/name/quantity/avg cost/cost value — no current price, no P&L, nothing that told a user what their portfolio was actually worth today, unlike a real brokerage's holdings screen. `portfolio.holdings.build_portfolio_market_summary` fixes that using data this app already has:
- **`last_price`/`previous_close` come from the two most recently ingested `PriceHistory` rows**, not a live intraday tick — this app has no real-time market data subscription tied to arbitrary held symbols (the `/live-market` mock ticker is a separate, unrelated demo feed over 4 fixed symbols). "Day's P&L" therefore means the most recent ingested trading day's close vs. the one before it — the honest equivalent for an end-of-day-updated app, not an approximation of real-time movement, and documented as such directly in the API response's schema docstring and on the Holdings page itself (`"vs. most recent ingested close, not live intraday"`).
- **A symbol with no ingested price history doesn't break the page or silently vanish:** `has_price_data=False`, every price/P&L field is `null`, and `current_value` falls back to `invested_value` so portfolio totals aren't understated by an untracked symbol — the frontend renders "—" for that row's LTP/Day Chg%/P&L rather than a fabricated number.
- **Realized P&L (from closed/sold positions) is deliberately not computed.** `Position.avg_cost` reflects the weighted-average cost of currently-held shares (see `crud.recompute_position_from_trades` below) — this codebase doesn't record the cost basis at the *moment* of each historical sale, so a correct realized-gain figure isn't derivable after the fact without a schema change (e.g. persisting each SELL's gain at execution time). The Holdings page shows "Realised P&L: not tracked yet" rather than a wrong or fabricated number.
- **A new endpoint, not an extension of `GET /portfolio/positions`:** kept the existing `PositionRead` response shape untouched (zero regression risk on its existing consumers/tests) and added `GET /portfolio/positions/summary` as a separate, additive resource — the same pattern `/predict/portfolio_data/{account_id}` and `/backtesting/results` already established for "a new page needs a new real-data view" rather than overloading an existing endpoint's contract.

**Position quantity/avg_cost are now recomputed from the full `Trade` ledger, not incrementally mutated.** `crud.apply_trade_to_position` used to update `Position.quantity`/`avg_cost` in place on every new trade (a running total, computed once and then trusted forever after). Flagged directly: that's only correct as long as `Trade` rows are never edited or deleted, and a manual-entry portfolio tracker is exactly the kind of feature that eventually needs "fix a typo'd trade" or "delete a duplicate." `crud.recompute_position_from_trades(db, account_id, instrument_id)` replaces it — it re-reads every `Trade` for that (account, instrument) pair ordered by `trade_date` (real economic order, not insertion order) and replays them from scratch via the pure, independently-testable `_replay_trades_into_position()` (standard weighted-average-cost: a BUY updates `avg_cost`, a SELL reduces `quantity` without touching it). Produces identical results to the old incremental approach today (trades are still append-only), but makes the position provably derived from its transaction history rather than a separately-maintained value that *should* match it — and means a future edit/delete-trade endpoint gets a correct position for free by calling this same function again, instead of needing its own reversal math. Both call sites (`portfolio.service.record_trade` and `broker.service`'s trade sync) were updated; `PositionMarketData.invested_value` (`quantity * avg_cost`) and the six predictive pages' real-data weights inherit the fix automatically since they all read from `Position`.

**Phase 2 design note — why factor/attribution/optimization/alerts stay stateless:** these endpoints take their data (return series, weights, prices, betas) directly in the request body rather than reading from the DB, deliberately preserving the `analytics` package's "pure function over HTTP" property from Phase 1. This is what makes every one of them independently unit-testable with plain Python inputs (see `tests/test_factors.py`, `test_attribution.py`, `test_optimization.py`, `test_alerts.py`). The one DB-backed Phase 2 addition is **daily price history ingestion** (`market_data.price_history_service` + the `PriceHistory` table) — a real, persisted feature — but it feeds these stateless endpoints rather than being auto-wired into them: fetch a series with `GET /market_data/price_history/{symbol}`, compute returns client-side (or in a future orchestration layer), and pass them to `/analytics/factors` etc.

**Factor model caveat:** `analytics.factors.generate_synthetic_factor_returns()` is a deterministic, seeded stand-in for a real factor data vendor (Barra, Axioma, …) — same pattern as the AI summary being rule-based rather than LLM-backed. Swap that one function for a real loader later; the regression (`compute_instrument_betas`, OLS or Ridge) and exposure/correlation math don't need to change.

- `streaming` — a mock live price generator (`market_stream.py`, random-walk ticks for a fixed symbol set — swap for a real Polygon/Alpha Vantage feed without touching anything downstream), a `RiskEngine` that re-runs the same volatility/drawdown/correlation/factor-drift primitives from `analytics`/`alerts` against a rolling price window on every tick, an `AIMonitor` that reacts to whatever risk events come out of that with rule-based commentary, and a `ConnectionManager` — a small pub/sub dispatcher that fans a channel's messages out to every subscribed WebSocket. Three routes ride on it: `/ws/market`, `/ws/alerts`, `/ws/ai`.
- `broker` — an Alpaca REST client (API key/secret auth) plus `sync_positions`/`sync_trades` services that map Alpaca's position/order shapes onto the same `portfolio.crud` functions the CSV importer uses. Credentials registered via `POST /broker/connect` are held in an in-memory dict (not persisted — a real deployment needs an encrypted secrets store) and picked up by a periodic background sync task started at app startup.

**Phase 3 design notes:**
- **Event-driven, not polling:** `MarketStream.tick()` runs on an `asyncio` background task (started in `main.py`'s `lifespan`), and pushes directly through `ConnectionManager.broadcast()` — there's no polling on the client side; each tick evaluates risk and (if anything tripped) generates AI commentary in the same pass, all three pushed to their respective WebSocket channels in one go.
- **Mock feed, real pipeline:** exactly like the Phase 2 factor model, the price *source* is the part standing in for a real vendor. The risk evaluation, event dispatch, and AI reaction pipeline downstream of `tick()` doesn't know or care that the prices are synthetic.
- **Every tick now carries real market context, not just a price:** each tick includes `exchange` (`EXCHANGE_BY_SYMBOL` — all four default symbols are NASDAQ-listed; an unrecognized symbol falls back to `DEFAULT_EXCHANGE` rather than guessing) and `market_open` (`is_us_equity_market_open()`, a regular-hours-only check — 9:30am–4:00pm ET, Mon–Fri, via `zoneinfo`). This was added because the `/live-market` page previously showed a bare symbol/price with no exchange, open/closed status, or human-readable timestamp — not something an industry-standard market data panel would ship with. **Known limitation:** `is_us_equity_market_open` doesn't consult a market-holiday calendar, so it will report "open" on a weekday holiday (Thanksgiving, etc.) — acceptable for a UI status dot on a mock feed, not for anything that gates real trading decisions.
- **Volatility is now session-aware, because a flat "Market Closed" badge next to a wildly-moving chart is a real bug, not just cosmetic:** `tick()` previously applied the same random-walk stddev (`0.004`) at every hour of every day. Flagged directly (the chart kept ticking exactly as hard while the badge said the market was closed). Fixed by scaling the walk to `EXTENDED_SESSION_VOLATILITY` (`0.0004`, 1/10th) whenever `is_us_equity_market_open()` is `False`, and `REGULAR_SESSION_VOLATILITY` (`0.004`, unchanged) during regular hours — matching real tickers, which do keep moving a little pre/post-market on real (if thin) volume rather than freezing solid. A fully frozen line outside 9:30–4:00 ET was considered and rejected as *less* realistic, not more.
- **No WebSocket auth, deliberately:** none of this app's REST endpoints actually verify the stub bearer token servers-side today (Phase 1's `AuthProvider` sets the header, but nothing checks it) — so adding real auth checks only to the new WebSocket routes would be security theater. Both need it before this goes anywhere near production; tracked as one gap, not two.
- **Broker credentials in memory only:** `broker.service._registered_credentials` is a plain module-level dict. It's enough to demo `/broker/connect` → periodic background sync, but it's wiped on restart and visible to anything running in-process. Replace with an encrypted, DB-backed credential store before this handles real accounts.
- **OAuth not implemented:** Alpaca's direct trading API uses API key/secret, which is what `AlpacaClient` implements. OAuth is Alpaca *Broker* API territory (a multi-tenant flow needing a registered OAuth app + redirect URI) — a real extension point, not built here.

- `predictive` — the forecasting layer: `volatility_forecast.py` (GARCH(1,1) and EGARCH(1,1) fit by maximum likelihood via `scipy.optimize`, plus EWMA and rolling realized volatility — all implemented from scratch on numpy/scipy, not a wrapped third-party library), `regime_detection.py` (a 1D Kalman filter for trend extraction, a rule-based 6-label regime classifier, and a simplified two-state Markov-switching model), `factor_forecast.py` (rolling-window beta regression with linear drift extrapolation, plus PCA via `np.linalg.svd`), `stress_propagation.py` (rolling correlation forecasting and a covariance-based shock-propagation model), `ml_signals.py` (scikit-learn `GradientBoostingClassifier`/`RandomForestClassifier` trained per-request on engineered return features for `probability_up`/`probability_down`, plus `IsolationForest` for anomaly detection), `portfolio_risk_forecast.py` (forward covariance via EWMA-scaled historical correlation, and Monte Carlo expected-drawdown simulation), and `insights.py` (a rule-based engine mapping all of the above into plain-language actions, in the same style as `ai.service.generate_summary`). Every endpoint is stateless, matching the `analytics` package's convention.

**Predictive-layer design notes:**
- **What's real math vs. what's a documented simplification:** GARCH, EGARCH, EWMA, the Kalman filter, and PCA are genuine implementations of those exact techniques — not stand-ins. The regime *classifier* is an explicitly-labeled heuristic (thresholds on volatility/trend/drawdown/autocorrelation), and the "Markov-switching" model is an explicitly-labeled simplification (states assigned by a volatility threshold, then an empirical transition matrix estimated from that sequence — not a jointly-estimated EM/MLE fit). Both are called out as such in their own docstrings, not presented as more than they are.
- **No LSTM/GRU/TCN/Transformer:** deliberately not implemented. Two independent reasons, either one sufficient on its own: (1) this environment's history of `pydantic-core`/`psycopg2`/`scipy`/`scikit-learn` all needing careful version selection to avoid missing compilers or Windows Application Control blocking specific native modules makes installing PyTorch/TensorFlow on a Python release this new a real, unbounded risk, not a one-line `pip install`; (2) training a sequence model on the small, single-request price windows this stateless architecture works with is statistically questionable regardless of environment — there usually isn't enough data in one request body for a deep sequence model to learn anything a tree ensemble wouldn't learn faster and more reliably. `ml_signals.py` uses scikit-learn tree ensembles instead — real trained-per-request models, not fabricated numbers.
- **Models train per request, not on a schedule:** `ml_signals.train_and_predict_direction()` fits a fresh classifier on whatever price history is in the request body, every call. That's honest (a real fit happens every time) but inefficient for production. The natural next step is a scheduled training pipeline: persist a fitted model (e.g. via `joblib.dump`) on a cron/background task similar to `broker.background.run_periodic_sync`, and have the endpoint load it instead of retraining — see the Integration Instructions below for the shape of that change.
- **`scikit-learn==1.7.2` pinned deliberately**, same story as `scipy==1.16.3`: newer releases (1.9.x) hit a different Application Control block on a different bundled native module (`_target_encoder_fast`) on this dev machine; 1.7.2 imports cleanly with the same `scipy` pin.
- **`GET /predict/portfolio_data/{account_id}` — real held-position data for the six predictive pages, not just for `DailyIntelligencePipeline`:** every `/predict/*` endpoint above is a stateless function over whatever prices/returns the request body carries, which meant the six predictive pages (Volatility Forecast, Regime Detection, Factor Forecast, Correlation & Stress, ML Signals, Predictive Portfolio Risk) required the user to hand-paste a return series to see anything — the one remaining "paste data in" workflow in an app that otherwise runs on real ingested data. This endpoint returns the same aligned real price/return series, equal-weighted market-proxy factor, and cost-basis weights `DailyIntelligencePipeline` already computes from an account's held positions — extracted into `app.market_data.portfolio_series.build_portfolio_return_series` so both consumers share one implementation instead of two that could drift apart. `require_account` gates it exactly like every other account-scoped endpoint (404, not 403, for another user's account). Manual paste is still available on every page (a fallback for a symbol not currently held); "My Holdings" is simply the default once an account with usable history is selected.
- **`dates_by_symbol` — added so the frontend's volatility charts can show a real date axis in "My Holdings" mode, not just an index.** `PortfolioReturnSeries`/`PortfolioDataResponse` now carry each symbol's real ISO calendar dates (`PriceHistoryPoint.price_date.isoformat()`), aligned 1:1 with `prices_by_symbol` and trimmed to the same trailing window every other aligned series already uses. Purely additive — every existing consumer of `build_portfolio_return_series`/`PortfolioDataResponse` (`DailyIntelligencePipeline`, the existing predictive-page wiring) is unaffected by the new field.
- **`forecast_garch`/`forecast_egarch` now annualize their output, fixing a real unit-consistency bug:** both used to return raw per-period (daily) volatility (~0.01-0.02 for a normal stock) while their sibling functions `ewma_volatility`/`rolling_realized_volatility` already annualized (multiplying by `sqrt(periods_per_year)`, ~0.20-0.30 for the same stock) — a ~16x (`sqrt(252)`) discrepancy discovered while adding frontend volatility-chart tooltips (see the frontend README's matching note). This wasn't cosmetic: `intelligence.pipeline.DailyIntelligencePipeline._compute_asset_signals` persists `forecast_garch`'s raw daily value straight into `Signal.volatility_forecast`, which the Daily Intelligence page displays as a percentage right next to the correctly-annualized `forward_volatility` — a real user would see e.g. "1.6%" next to "24.0%" for the same asset. It also fed `performance.evaluation_pipeline._score_signal`'s `error = abs(signal.volatility_forecast - outcome["realized_vol"])` (`realized_vol` is annualized, per `performance.realized_data.get_realized_outcomes`) and `performance.metrics._alt_volatility_model_errors`'s EGARCH-vs-realized comparison, so `SignalPerformance.error` and the Signal Intelligence "Volatility Forecast Error" panel's GARCH/EGARCH figures were both systematically wrong by the same ~16x. Fixed at the source: both functions now take the same `periods_per_year: int = 252` parameter `ewma_volatility`/`rolling_realized_volatility` already do, and multiply the forecast variance by it before taking the square root — every call site (the `/predict/volatility` endpoint, the daily pipeline, the alt-model error comparison) gets a correctly-annualized value with no call-site changes needed, since none of them passed a non-default `periods_per_year`. The frontend's `ANNUALIZATION_FACTOR` display-layer workaround has been removed now that the API returns already-annualized values.

- `intelligence` — the daily orchestration layer, and the first *stateful* (DB-backed) consumer of the `predictive` package. `pipeline.py`'s `DailyIntelligencePipeline` runs the entire predictive stack (volatility, regime, factor drift, correlation/stress, ML signals, forward risk, insights) for every account × tracked asset and persists one row per (portfolio, asset, day) via `repository.py`'s `SignalRepository` into the new `signals` table (`db/models/signal.py`). `scheduler.py` runs it once at startup and then on a configurable interval via `main.py`'s `lifespan`, broadcasting a `daily_signals_ready` event over a new `/ws/intelligence` channel (the same `connection_manager` singleton from `streaming`) each time it completes. `summary.py` aggregates a day's `Signal` rows into a portfolio-level narrative, exposed at `GET /ai/daily_intelligence`.

**Daily-intelligence design notes:**
- **No real user/auth system — `user_id` is honest about it:** this app has never had backend authentication (Phase 1's `AuthProvider` is a frontend-only stub; no endpoint anywhere verifies the bearer token it sends). The `signals` table has a `user_id` column as specified, but it's a nullable, unenforced UUID with no foreign key — stored for a future multi-tenant migration, never checked against anything today. `portfolio_id` is the column that's actually load-bearing, and it's a real FK onto `accounts.id` — "Account" is what already plays the "portfolio" role in this codebase, so that's what the pipeline scopes signals to, rather than inventing a parallel, unconnected "Portfolio" concept.
- **Data source is real `PriceHistory`, not the mock market stream (as of the post-Phase-0 fix below) — originally it wasn't:** `DailyIntelligencePipeline.run()` originally read from `streaming.market_stream.history` (the same rolling in-memory window Phase 3's `RiskEngine` uses), which meant every predictive signal in this app was generated from a synthetic random walk, not real prices — fine for an always-runnable demo, but not something a real user could trust. Once Phase 0 added real ingestion (`app/live_data`), this pipeline was rewired to read `PriceHistory` instead: it now scopes signals to each account's *actual currently-held assets* (not a fixed global symbol list — see `MIN_HISTORY_LENGTH`, still 35, now meaning 35 real trading days of ingested history per symbol), the same "operate on what's actually held" convention `performance`, `reports`, and `optimization` already followed. An account with no positions, or whose held assets have no ingested price history yet, now correctly produces zero signals instead of a demo set for symbols it doesn't own — a real, deliberate behavior change from before, not a bug. The mock stream and its own `RiskEngine`/live-ticker pages (`/live-market`, `/ws/market`, `/ws/alerts`) are unaffected — that's a genuinely different feature (a real-time UI demo), not something this fix touches. Position weights are still real when available (`portfolio.crud.list_positions`), falling back to equal weights across tracked symbols when a weight can't be derived. The alignment/factor/weights logic that used to live inline in `_aligned_price_history` has since been extracted to `app.market_data.portfolio_series.build_portfolio_return_series` (see the Predictive-layer design notes above) — this pipeline is now one of two callers, the other being `GET /predict/portfolio_data/{account_id}`.
- **Cross-dialect UUID column:** `db/types.py`'s `GUID` is a `TypeDecorator` that stores a native `UUID` column on PostgreSQL and a `CHAR(32)` hex string on SQLite — needed because `signals.id`/`signals.user_id` are UUIDs but the test suite runs against SQLite (`sqlalchemy.dialects.postgresql.UUID` alone would silently misbehave there). This is the standard, documented SQLAlchemy pattern for a portable UUID type, not a custom invention.
- **A real bug this caught before it shipped:** the WebSocket route was initially declared on the same `APIRouter` as the prefixed REST endpoints (`prefix="/intelligence"`), which silently mounted it at `/intelligence/ws/intelligence` instead of the intended top-level `/ws/intelligence` — an `APIRouter`'s `prefix` applies to every route registered on it, `@router.websocket(...)` included. A connectivity test (`client.websocket_connect("/ws/intelligence")`) caught it immediately; fixed by splitting the WebSocket route onto its own unprefixed `ws_router`, registered separately in `main.py`.

- `auth` — real user accounts and JWTs. `security.py` hashes/verifies passwords with `bcrypt` directly (not `passlib` — see design notes below). `jwt.py` mints and decodes short-lived access tokens and long-lived refresh tokens (HS256, secret from `settings.JWT_SECRET_KEY`). `service.py` implements register/authenticate/refresh. `dependencies.py` exposes `get_current_user` (an `HTTPBearer`-based FastAPI dependency used by every protected router) and `get_current_user_ws` (the same check for WebSocket routes, which read the token from a `?token=` query param instead of a header). `router.py` exposes `/auth/register`, `/auth/login`, `/auth/refresh`, and `/auth/me`.

**Phase 4 design notes — auth:**
- **Why `bcrypt` directly, not `passlib`:** `passlib`'s bcrypt backend has a known incompatibility with `bcrypt>=4.1` (it probes `bcrypt.__about__.__version__`, which newer `bcrypt` releases removed, raising at import/hash time). Calling `bcrypt.hashpw`/`bcrypt.checkpw` directly sidesteps the dependency entirely — one fewer library, and no version-compatibility gap to track.
- **Why a FastAPI dependency instead of ASGI middleware:** `get_current_user` is a normal `Depends(...)`, applied either per-route or once at `APIRouter(dependencies=[...])` for a whole router. This makes "does this endpoint require auth" visible in the router's own declaration (or its single `dependencies=` line) rather than living in a separate middleware file that has to special-case public routes like `/auth/login` and `/health`. The trade-off is that every protected router needs that one line — a small, explicit cost in exchange for not needing a path-exclusion list anywhere.
- **`/auth/me` isn't in most JWT-auth specs but is necessary here:** `/auth/login` and `/auth/register` return tokens, not a full user profile beyond what's already in the response body — the frontend needs a way to fetch `{id, email}` after a token *refresh* (when there's no fresh login/register response to read a user object from). `GET /auth/me` fills that gap; it's a one-line addition (`return current_user`, auth-gated) with no new design surface.
- **WebSocket auth via query param, not header:** browsers cannot set custom headers (like `Authorization`) on the WebSocket handshake, so every WS route now takes `token: str | None = None` as a query parameter, resolves it via `get_current_user_ws`, and calls `await websocket.close(code=1008)` (policy violation) *before* accepting the connection if that fails. This closes the "no WebSocket auth, deliberately" gap called out in the Phase 3 notes above.

**Multi-tenancy — every existing resource is now scoped to `user_id`:**
- **`accounts.user_id` is a required FK, not optional:** every `Account` ("portfolio") now belongs to exactly one `User`, `ON DELETE CASCADE`. `Account.name` uniqueness moved from a global unique constraint (a genuine pre-existing bug — two different users could never both name an account "Main") to `UniqueConstraint("user_id", "name")` — unique per user instead.
- **Ownership checks return 404, not 403:** `portfolio.service.require_account(db, account_id, user_id)` raises `NotFoundError` (404) rather than a `ForbiddenError` (403) when `account.user_id != user_id`. This is deliberate: a 403 confirms the resource exists but isn't yours; a 404 doesn't leak whether the ID belongs to someone else at all. Every cross-user access check in this codebase (portfolio, intelligence, AI, broker) follows this same pattern.
- **Stateless routers get one line, not a rewrite:** `analytics`, `alerts`, `predictive`, and `market_data` don't store or return per-user data — they're pure functions over the request body, same as before. Rather than adding `current_user` to every handler, each router gets a single `dependencies=[Depends(get_current_user)]` on its `APIRouter(...)` declaration, so every route on it requires a valid token without individually touching each function signature.
- **`signals.user_id` is now a required, enforced FK** (previously a nullable, unchecked column — see the Daily-Intelligence design notes above for the "no real user/auth system" caveat that's now resolved). `SignalRepository`'s `upsert`/`get_latest`/`get_history` all take a required `user_id` and filter on it.
- **The daily pipeline still needs an unscoped path:** `intelligence.pipeline.DailyIntelligencePipeline.run(user_id=None)` — the background scheduler calls it with no `user_id` (meaning "run for every user's accounts"), while `POST /intelligence/run_now` calls it with `user_id=current_user.id` to scope an on-demand run to the calling user only. `portfolio.crud.list_all_accounts(db)` (new, unscoped) backs the former; `list_accounts(db, user_id)` (now required) backs the latter.

**Broker credentials — encrypted at rest, not in-memory:** Phase 3's `broker.service._registered_credentials` module-level dict (explicitly called out there as a gap — "wiped on restart and visible to anything running in-process") is gone. `broker.encryption.py` wraps `cryptography.fernet.Fernet` (symmetric, authenticated encryption) keyed by `settings.BROKER_ENCRYPTION_KEY`; `broker.credential_repository.BrokerCredentialRepository` reads/writes the new `broker_credentials` table, storing `api_key`/`api_secret` only in encrypted form (`api_key_encrypted`/`api_secret_encrypted` columns) and decrypting on read. `connect_broker(db, user_id, account_id, credentials)` upserts by `(user_id, account_id, broker)`; the periodic background sync (`broker.background`) now iterates `BrokerCredentialRepository(db).list_all()` instead of the old dict, so it survives a restart and isn't tied to process memory.

**Test fixture design — how ~90 pre-auth tests kept working unmodified:** `tests/conftest.py`'s `client` fixture now registers a real user via `/auth/register` and attaches the returned access token to every request the `TestClient` instance makes (`test_client.headers.update({"Authorization": f"Bearer {token}"})`) before handing it to the test. Because `TestClient.headers` persists across every call made through that instance, this one change is what let the large majority of tests written before auth existed keep passing without individually touching each one — they were already calling `client.get(...)`/`client.post(...)`, and those calls now simply carry a valid token. A second fixture, `second_client`, registers a different user for multi-tenant isolation tests; a third, `raw_client`, is a plain unauthenticated `TestClient` for testing the auth endpoints and unauthenticated-request rejection paths themselves.

**Data flow:** client → router (FastAPI, now behind `get_current_user`) → service (business logic, raises `AppError` subclasses) → crud (SQLAlchemy, now scoped by `user_id`) → PostgreSQL. `market_data` inserts a Redis cache-aside step between the service and the external HTTP call. Analytics endpoints skip the DB entirely — they're pure functions exposed over HTTP, gated by auth but not scoped by user.

- `live_data` — Phase 0, a data-*preparation* utility rather than a feature: real daily OHLCV ingestion from Yahoo Finance for a fixed ticker universe, both as a standalone CLI (`cli.py`, for a one-off or cron-scheduled run against a deployed backend) and as an in-process API (`router.py`, for the frontend's Data Validation page). `tickers.py` (the universe), `fetch_market_data.py` (the real HTTP client), `ingest_helpers.py` (pure CSV-building/gap-detection logic shared by both call sites), `validation.py` (pure row validation, plus the CLI's HTTP-fetching wrapper), `auth_session.py` (the CLI's login/re-login HTTP client), `ingest_runner.py` (the CLI's fetch-then-POST orchestration with retries). `seed_portfolio.py` is a separate, standalone dev-seeding script (not part of the `TICKER_UNIVERSE`/`cli.py` production ingestion path) — see below.

**Seeding a diverse test portfolio (`python -m app.live_data.seed_portfolio`):** every fixture and demo flow elsewhere in this codebase uses 2-7 symbols, which is enough to exercise a single endpoint but not enough to meaningfully test a factor model, an optimizer's sector caps, or a diversified-portfolio risk forecast. This script fetches real Yahoo Finance OHLCV for 50 real, well-known tickers across five sectors (`SECTOR_TICKERS`: Technology, Financials, Industrials/Manufacturing, Consumer Staples/FMCG, and a "Smaller-Cap" bucket — smaller relative market cap than the other four buckets, not verified index membership), ingests it into `PriceHistory` exactly like `cli.py ingest_all` does, then creates (or reuses, by email) a test user and account and buys roughly an equal dollar amount (`--per-position`, default $10,000) of every symbol. Reads/writes the database directly via `SessionLocal` (like `app.backtesting.cli`) — no running backend/HTTP login required, unlike `cli.py ingest_all`. Idempotent: re-running it reuses the same user/account by email/name and simply buys each symbol again (growing the position) rather than erroring or duplicating anything. Verified end-to-end against a real Postgres dev database: all 50 symbols ingested (251 real trading days each) and all 50 positions bought on the first run, then confirmed live in the browser that Factor Forecast's "My Holdings" mode picks up all 50 real symbols and computes real (non-fabricated, genuinely varied) betas per symbol. **Not covered by the automated pytest suite**, matching the same precedent already set by `app.backtesting.cli` and `app.live_data.cli` — both are also untested CLI orchestration scripts, since what they call (`fetch_all`, `ingest_price_history_csv`, `record_trade`, `register_user`, `create_account`) already has its own test coverage elsewhere, and the scripts themselves are thin, run-once-in-a-while dev glue around it.

**Phase 0 design notes — live data ingestion:**
- **Real network calls, not mocked data:** `fetch_ohlcv` genuinely calls `https://query1.finance.yahoo.com/v8/finance/chart/{symbol}` — Yahoo's public, undocumented, unofficial chart endpoint. No API key needed (unlike AlphaVantage), which is why it was chosen here — but "unofficial" means Yahoo could change or block it without notice; if it ever breaks, the fix is entirely contained to `fetch_market_data.py` (every other file in this package consumes the same normalized row shape regardless of provider). Verified against the live endpoint (not just mocked) while building this: fetched real AAPL and BTC-USD data, confirmed weekday-only sessions for AAPL, all-calendar-day sessions for BTC-USD, and correct trading dates from the `gmtoffset`-shifted timestamps.
- **Timezone normalization:** each session's timestamp is a UTC instant; the correct *trading date* is the exchange's own local calendar day. `fetch_ohlcv` shifts by the response's own `meta.gmtoffset` (seconds) before taking the date, rather than assuming UTC — otherwise a session near a UTC date boundary could land on the wrong calendar day.
- **Weekends/holidays vs. genuinely missing data are different concerns, handled differently:** Yahoo's chart API already only returns real trading sessions, so no explicit weekend/holiday filtering is needed on the way in for normal equities/ETFs (a defensive weekday filter still runs, in case that ever changes) — but crypto (`BTC-USD`, detected via a `-USD` suffix heuristic in `tickers.is_continuously_traded`) genuinely trades every calendar day, so it is *not* weekday-filtered. Separately, `ingest_helpers.compute_missing_days` detects real gaps — comparing against `pandas.bdate_range` (business days) for normal symbols and `pandas.date_range` (every calendar day) for continuously-traded ones — so a real weekend is never reported as "missing" for AAPL, and a real gap in BTC-USD's daily data is never hidden by assuming weekends don't count.
- **Only `symbol,date,close` is actually persisted, even though full OHLCV is fetched:** `/market_data/price_history/ingest` (built in Phase 2, unmodified here) only accepts and stores that CSV schema — `PriceHistory` has no open/high/low/volume columns. `fetch_ohlcv`'s full OHLCV return value is available to anything consuming it directly (e.g. local inspection via `cli.py fetch_all`), but `ingest_helpers.build_ingest_csv` deliberately narrows to what the destination table can actually hold. Extending the schema to store full OHLCV would be a real, separate change — this is a data-*preparation* phase for the existing endpoint, not a new-feature phase, so the endpoint itself was left alone.
- **Two call paths sharing one validation/ingestion core, for two different environments:** the standalone CLI (`AuthenticatedSession`, `ingest_runner.py`) talks to a *running, deployed* backend over real HTTP with a real login — appropriate for a decoupled, possibly-cron-scheduled job that might run from a different machine than the server. The in-process `/live_data` router calls the exact same `fetch_market_data`/`ingest_helpers`/`validation` functions directly against its own `db` session and `price_history_service.ingest_price_history_csv` — no HTTP loopback to itself — appropriate for a button click in the app the CLI's HTTP client has no reason to serve. Both paths call identical pure functions, so a bug fix or behavior change in one applies to both automatically.
- **The CLI's `AuthenticatedSession` logs in once and re-logs-in on a 401** rather than requiring a manually-copied, 15-minute-lived access token — a full `ingest_all` run across 7 tickers (with retries and rate-limit sleeps) can plausibly outlive a single access token, so this makes the CLI actually reliable for that instead of just working by coincidence on a fast run.
- **Retries are per-symbol, not all-or-nothing:** `run_ingestion_for_symbol` retries up to 3 times (linear backoff) before giving up on that one symbol; `run_ingestion_for_all`/`fetch_all` continue past a symbol that ultimately fails rather than aborting the whole batch, matching this codebase's established "never let one bad input block everything else" pattern from every other pipeline.
- **`/live_data/*`'s "multi-tenant isolation" looks different from every other phase's, because `PriceHistory` genuinely is different:** it's global, shared market reference data keyed by instrument, not by user or account (see `db/models/price_history.py` — there's no `user_id`/`account_id` column at all, unlike `Signal`, `SignalPerformance`, `WeeklyReport`, `OptimizationResult`). The router still requires a valid login (`dependencies=[Depends(get_current_user)]`) and rejects unauthenticated requests with 401, but deliberately does *not* filter by `current_user.id` — two different authenticated users triggering ingestion or reading status see and affect the exact same shared rows, which is correct behavior for real market data, not a bug. The test suite's "isolation" test for this phase verifies exactly that (same data visible to both users), rather than testing data segregation the way every other phase's isolation tests do.

- `backtesting` — added after a platform review flagged two things missing before any predictive-signal claim could be trusted: (1) `DailyIntelligencePipeline` was still generating every signal from the Phase 3 mock random-walk stream, never from real data, and (2) nothing had ever checked the ML signal's actual hit rate against real historical outcomes. `walk_forward.py` fixes the second; the `intelligence` package's own entry above documents the fix for the first.

**Backtesting design notes:**
- **Walk-forward, not a single train/test split, and why that distinction matters:** `backtest_ml_direction_signal` retrains `predictive.ml_signals.train_and_predict_direction` at every single day in the tested range, using only `prices[:i+1]` to predict day `i+1` — the model never sees the day it's being scored against. A single random train/test split would not actually guarantee this (a random split can put a chronologically later day in the training set and an earlier day in the test set), so it was rejected in favor of the slower, but actually lookahead-safe, walk-forward approach. `tests/test_walk_forward.py` has a dedicated test asserting this directly: it captures every training window the model receives and confirms the day-being-predicted's price is never in it.
- **Always reports two baselines, not just the model's own number:** a "hit rate" alone is meaningless without something to compare it to. Every result includes a random-baseline comparison (50%) and an "always predict up" baseline (the fraction of days that were actually up — a naive momentum stand-in), plus whether the model beat each one.
- **The honest result, from a real run against 2 years of real ingested Yahoo Finance data across the full ticker universe (gradient-boosting model):** the ML signal beat the random baseline on 4 of 7 symbols and the "always-up" baseline on only 2 of 7 (TSLA, BTC-USD) — AAPL and MSFT actually *underperformed both baselines*, and the mean daily strategy return was negative on AAPL, MSFT, and NVDA despite each of those being net positive on buy-and-hold over the same window. This is not a tuned or cherry-picked result — it's what running `python -m app.backtesting.cli run` actually produces. It's the honest answer to "does this actually work," and the honest answer today is: not consistently, not without further work. See the Integration Instructions below to reproduce it or run it against a different symbol set/model.
- **This backtests the ML signal only, not the full predictive stack:** GARCH volatility, the regime classifier, and the factor model don't have an equally direct "hit rate" to score in the same way (a volatility forecast's error can be measured, but there's no natural "did it beat a coin flip" framing) — scoped out of this pass to keep it shippable rather than blocking on backtesting every predictive component at once. A real product decision (do you ship the ML signal as-is, retune it, or drop it from anything user-facing) should happen only after seeing numbers like these, not before.
- **Results are now persisted and surfaced in the product, not just printed by the CLI:** `BacktestResult` (global, shared data — one row per `(symbol, model_type)`, upserted like `PriceHistory`) is written by both `app.backtesting.cli`'s `run` command and the in-process `POST /backtesting/run` endpoint, sharing the same `BacktestRepository`. `GET /backtesting/results` powers the Signal Intelligence dashboard's "Real Backtest Validation" panel — the frontend now shows the actual, honestly-computed hit rate and baseline comparison per symbol, not just the app's own internally-tracked (and much easier to look good on) rolling alpha score. `POST /backtesting/run` is capped at 5 symbols per call to keep the synchronous request from hanging too long — use the CLI for the full ticker universe.
- **Feature engineering was tried and, checked honestly, did not help — reported as a negative result, not spun as a win:** the original ML model used only 5 short-window (5-day) momentum-derived features. After the baseline backtest above showed it losing to both baselines on most symbols, `predictive.ml_signals._engineer_features` was expanded to 8 features — the original 5 plus a 10-day momentum, a 10-day volatility, and `distance_from_moving_average` (a mean-reversion-flavored signal, genuinely different in kind from the momentum features, not just another momentum window). Re-running the identical walk-forward backtest against the identical real 2-year dataset (same 7 symbols, same gradient-boosting model) gave:

  | Symbol | Hit rate (5 feat → 8 feat) | Beats random (before → after) | Beats always-up (before → after) |
  |---|---|---|---|
  | AAPL | 45.3% → 46.8% | No → No | No → No |
  | MSFT | 49.2% → 46.2% | No → No | No → No |
  | TSLA | 53.4% → 51.2% | Yes → Yes | Yes → Yes |
  | SPY | 53.6% → 51.0% | Yes → Yes | No → No |
  | QQQ | 50.8% → 52.1% | Yes → Yes | No → No |
  | NVDA | 50.1% → 50.5% | Yes → Yes | No → No |
  | BTC-USD | 50.5% → 50.5% | Yes → Yes | Yes → Yes |

  Every symbol's pass/fail verdict against both baselines is identical before and after (still 5 of 7 beat the random baseline, still only TSLA and BTC-USD beat the always-up baseline). Raw hit rates moved in both directions — AAPL/QQQ/NVDA improved slightly, MSFT/TSLA/SPY got worse, BTC-USD unchanged — netting out to no real gain. This is exactly the outcome the re-run was designed to catch: "more features" was an intuition, not a result, and re-running the identical backtest against the identical data showed the intuition didn't pay off here. The 8-feature version is still what's in `main` (it's not actively worse either), but it should not be described as an improvement, and further ML work on this signal should look at a different lever than adding more momentum/trend-derived features — e.g. a fundamentally different feature family, a longer/shorter prediction horizon, or per-symbol model selection — rather than more of the same.

- `optimization` — the Phase 7 portfolio optimization and allocation layer: `optimizer.py` (`OptimizerCore`, five allocation methods), `rebalance.py` (`RebalancingEngine`, target-vs-current trade planning), `ai_allocation_analyst.py` (rule-based narrative over an optimization result), `repository.py` (CRUD for `optimization_results`), and `router.py`.

**Phase 7 design notes — portfolio optimization:**
- **Builds on Phase 2's `analytics.optimization`, doesn't replace it:** that module's `minimize_variance`/`maximize_sharpe`/`risk_parity` are stateless functions over pasted return data, reachable at `/analytics/optimize` — still there, still used by the Optimization page at `/optimize`. `OptimizerCore` is a separate, DB-backed engine: it reads a real account's positions, real ingested `PriceHistory`, and real persisted `Signal`/`SignalPerformance` data rather than taking numbers in a request body, and adds three methods (`factor_aware`, `regime_aware`, `ml_enhanced`) and a fuller constraint set (turnover limits, a cash buffer, a risk target) that the stateless endpoint doesn't have.
- **Reuses `predictive.portfolio_risk_forecast.forward_covariance_matrix` for both "forward volatility" and "covariance matrix" at once:** that Phase 3 function already returns per-asset EWMA-forecasted volatility *and* the full forward-looking covariance matrix (vol-rescaled historical correlation) from one call — exactly the two inputs the Phase 7 spec lists separately. `monte_carlo_expected_drawdown` (also Phase 3) is reused unchanged for the `expected_drawdown` output.
- **The optimized universe is currently-held assets only:** `OptimizerCore` reallocates among assets the account already holds — it doesn't propose new universe members. An asset without at least 3 ingested `PriceHistory` points in the last 90 days is excluded from the optimized universe (not from the account) and shows up in `symbols_excluded`/`rationale.notes`; the rebalance plan will then propose fully exiting it, since it can't appear in `optimal_weights`.
- **A documented, simple expected-return model, not a fitted forecast:** `_expected_returns()` is the historical annualized mean return, tilted by the latest signal's `ml_prob_up` (±5% annualized at full confidence). `ml_enhanced` uses `_ml_expected_returns()` instead — signal-only returns (±15% tilt, scaled up further by that asset's own rolling alpha score), with no historical-mean assumption at all. This is the genuine difference between "mean-variance"/"factor-aware"/"regime-aware" (all use the historical-mean-tilted model) and "ml-enhanced" (signal-driven only) — not just a labeling difference.
- **`factor_aware` adds a quadratic penalty**, not a hard constraint, on the gap between the portfolio's net market beta (weighted sum of each asset's latest `Signal.factor_drift.market.current_beta`) and `constraints.target_market_beta` (default 1.0) — `FACTOR_PENALTY_WEIGHT` is a heuristic constant. `regime_aware` instead scales the variance term of the objective by a regime-dependent risk-aversion multiplier (`REGIME_RISK_AVERSION`: 2–3x more conservative in risk-off/rate-shock/liquidity-crisis, 0.5–0.6x more aggressive in risk-on/momentum) — both are named, adjustable heuristics, in the same spirit as the regime classifier's own thresholds.
- **`risk_target` is advisory, `sector_caps`/`turnover_limit`/`max_weight`/`cash_buffer` are hard constraints:** if adding the risk-target constraint makes the problem infeasible, `_run_scipy` retries once without it (recorded as `risk_metrics.risk_target_met = False`) rather than failing the whole run over one soft preference. The others are real constraints a user explicitly configured; if they're mutually infeasible (e.g. a sector cap on a group that covers 100% of the current universe combined with no cash buffer), optimization raises a clear error rather than silently ignoring the constraint — matching `analytics.optimization`'s existing behavior on non-convergence.
- **The initial guess is the current portfolio, not a uniform split:** `x0` is the current weights (rescaled to the target sum, clipped into bounds) rather than `1/n` each — a much better starting point for SLSQP when a turnover limit tightly constrains how far the solution can move, and a real robustness improvement (not just a test-passing hack) caught by a turnover-limit test failing to converge from a uniform start during this phase's own verification.
- **`rationale` is a flexible JSON container, not just explanatory text:** alongside the human-readable regime/factor adjustment notes, it holds the request's resolved constraints, the current-weights snapshot, factor exposures, alpha scores, regime context, and the full rebalance plan — everything needed to reconstruct a historical `OptimizationResultRead` later without re-querying live portfolio state (which changes). `optimization_results.portfolio_id` is an `Integer`, not the `UUID` in the spec's literal column list — same documented deviation as `WeeklyReport`/`SignalPerformance`, since `Account.id` has always been a plain integer PK in this schema.
- **No WebSocket event for this phase** — unlike Phase 5/6, the Phase 7 spec doesn't ask for one, so none was added (`POST /optimization/run` is a direct, synchronous request/response like `/analytics/optimize` always has been).

- `reports` — the Phase 6 weekly investor reporting layer: `report_builder.py` (`WeeklyReportBuilder`, assembles one structured JSON report per (user, portfolio) per calendar week), `ai_weekly_analyst.py` (rule-based narrative over that report), `pdf_builder.py` (renders the same report into a PDF), `repository.py` (CRUD for `weekly_reports`), `scheduler.py` (the Sunday-23:00-UTC cron-like job), and `router.py`.

**Phase 6 design notes — weekly investor reporting:**
- **A real calendar-aware scheduler, not a fixed interval:** every prior scheduled job in this codebase (`intelligence.scheduler`, `performance.scheduler`) just sleeps a fixed number of seconds in a loop — fine for "run daily," wrong for "run every Sunday at 23:00 UTC." `reports.scheduler.seconds_until_next_run(reference)` computes the exact number of seconds from `reference` (defaults to now, UTC) until the next Sunday 23:00 UTC — strictly in the future, so a call made at exactly that instant correctly rolls to the *following* week rather than firing twice — and `run_weekly_report_scheduler_forever` sleeps that long, runs, and repeats.
- **`week_bounds(reference)`** returns the Monday-through-Sunday week containing (or most recently completed before) `reference`: if `reference` is itself a Sunday, that same day is `week_end` (what the scheduler wants when it fires); otherwise `week_end` is the most recent prior Sunday. `WeeklyReportBuilder.build()` also computes the *previous* week's bounds (`week_start - 7`/`week_start - 1`) for every week-over-week comparison in the report (volatility change, alpha score change, drawdown change).
- **Weekly returns come from `PriceHistory`, reusing Phase 2's attribution math directly:** `_weekly_returns()` reads real, calendar-dated closing prices for the week's start/end (same reasoning as Phase 5's evaluation pipeline — the mock market tick stream has no notion of trading week), then calls `analytics.attribution.compute_position_returns`/`compute_contributions`/`compute_portfolio_return` unchanged — the same functions the Attribution page already uses, applied here to a real week's start/end prices instead of user-pasted data.
- **A deliberately different alpha score than the Signal Intelligence dashboard's:** `alpha_engine.compute_alpha_score` (Phase 5) is a 90-day *rolling* score. A weekly report should score against what actually happened *this specific week*, so `WeeklyReportBuilder._weekly_alpha_score()` recomputes the same `hit_rate * directional_accuracy * sharpe_contribution` formula from scratch using only that week's `SignalPerformance` rows — genuinely different from, not a duplicate of, the rolling dashboard figure. Both are valid; they answer different questions ("how good is this signal generally" vs. "how did it do this week").
- **Regime transitions, stress events, and correlation spikes are derived from persisted `Signal` fields, not the live (ephemeral, in-memory, non-date-indexed) `streaming.risk_engine.event_log`:** a "dominant regime" is computed per day (the most common `Signal.regime` across assets that day) and a transition is logged whenever consecutive days' dominant regimes differ; a "stress event" is any day-asset `Signal.stress_impact.portfolio_impact_pct` beyond ±5%; a "correlation spike event" is any day-asset `Signal.correlation_spike_prob` above 0.5. Both thresholds are named constants in `report_builder.py`, adjustable.
- **The PDF is generated once, at build time, and stored as a blob — not rendered on every GET:** `pdf_builder.generate_weekly_report_pdf()` runs inside `run_now`/the scheduler alongside `report_json`, and `GET /reports/latest/pdf` just serves the stored `pdf_blob`. **`fpdf2`** (pure Python, no compiled/native extensions) was chosen deliberately over `reportlab` or similar, given this project's repeated history of native-module install issues on this Windows environment (scipy/scikit-learn both needed careful version pinning to avoid Windows Application Control blocking a compiled submodule) — a PDF library with no native code to block sidesteps that risk entirely.
- **`multi_cell`'s default cursor behavior is a real gotcha, caught by testing:** `fpdf2`'s `multi_cell(new_x=XPos.RIGHT)` default leaves the text cursor wherever the last wrapped line ended, not back at the left margin — so a second `multi_cell` call right after can find almost no horizontal space left and raise `FPDFException("Not enough horizontal space to render a single character")`. Fixed by passing `new_x="LMARGIN", new_y="NEXT"` explicitly on every line.
- **`portfolio_id` on `weekly_reports` is an `Integer`, not the `UUID` in the Phase 6 spec's literal column list** — `Account.id` has always been a plain integer PK in this schema (see `Signal.portfolio_id`, `SignalPerformance.portfolio_id`), so this follows the existing type rather than introducing a UUID-vs-integer inconsistency onto the one table that would have it.
- **One (user, portfolio) gets at most one report per week:** `weekly_reports` has a unique constraint on `(user_id, portfolio_id, week_end)`; re-running for a week that already has a report updates it in place, matching `Signal`/`SignalPerformance`'s upsert pattern.
- **`/ai/weekly_report` re-exposes the report's already-embedded `ai_analysis`, it doesn't regenerate it:** `WeeklyReportBuilder.build()` calls `ai_weekly_analyst.generate_weekly_analysis()` itself and embeds the result in `report_json`, so the AI narrative is always in sync with the report it describes; the endpoint is a thin, `/ai/*`-prefixed read of that same data, mirroring `/ai/daily_intelligence`'s relationship to `Signal` rows.

- `performance` — the Phase 5 signal-accuracy and alpha-scoring layer: `realized_data.py` (looks up what actually happened to an asset after a signal was generated), `evaluation_pipeline.py` (`EvaluationPipeline`, the daily job that scores signals against reality), `metrics.py` (rolling accuracy/ML/alpha metrics per asset), `alpha_engine.py` (alpha scoring and Tier 1/2/3 ranking), `ai_alpha_analyst.py` (rule-based narrative over all of the above), `repository.py` (CRUD for the two new tables), `scheduler.py`, and `router.py`.

**Phase 5 design notes — signal accuracy and alpha scoring:**
- **Evaluation reads from `PriceHistory`, not the mock market tick stream:** `DailyIntelligencePipeline` (Phase "Daily Intelligence") generates signals against `streaming.market_stream`'s rolling, calendar-agnostic tick window — fine for producing a signal, useless for asking "what happened on the 3rd trading day after this signal was made," which needs real, calendar-dated prices. `realized_data.get_realized_outcomes` reads the persisted `PriceHistory` table instead (populated via `POST /market_data/price_history/ingest`), and horizons are counted in *trading days actually present* in that table (the 1st/3rd/7th row on or after the signal's date), not literal calendar-day offsets — robust to weekends/gaps in whatever was ingested. The consequence, stated plainly: the evaluation pipeline stays dormant for a symbol until real price history exists for it. That's a deliberate tradeoff (never fabricate an outcome) consistent with every other "not enough data yet" gap already documented in this codebase (the daily pipeline's own mock-stream warm-up, GARCH's 20-observation minimum, etc.).
- **One `Signal` is evaluated at most once:** `signal_performance` has a unique constraint on `signal_id`; re-running the pipeline against an already-evaluated signal is a no-op (it's excluded from the "pending" query entirely, not re-scored). `SignalMetrics` rows, by contrast, are recomputed and overwritten every time new performance data lands for that (user, portfolio, asset, date).
- **`alpha_contribution` and its benchmark:** this codebase has no real market-index endpoint, so the evaluation pipeline computes a cross-sectional equal-weighted benchmark — the average realized 1-day return across every signal evaluated in the *same run* — the same role `streaming.risk_engine.compute_market_proxy` plays for the "market" factor elsewhere. `alpha_contribution = (realized_return - benchmark_return) * predicted_direction_sign`: positive when the signal correctly called out-/under-performance relative to that benchmark, negative when it called the wrong direction.
- **Two directional metrics that sound similar but track different signals:** `hit_rate_1d/3d/7d` score the ML classifier's call (`Signal.ml_prob_up` thresholded at 0.5) against the realized return at each horizon; `directional_accuracy` separately scores the simpler Kalman trend-follow call (`Signal.trend_direction`) against the realized 1-day return. They're computed from the same rows but are genuinely independent — a signal can have a high ML hit rate and a low trend-following accuracy, or vice versa.
- **`alpha_score = hit_rate_1d * directional_accuracy * max(sharpe_contribution, 0)`**, where `sharpe_contribution` is the mean-over-standard-deviation of the rolling `alpha_contribution` series (a literal Sharpe ratio of that series). `alpha_engine.compute_alpha_score` computes this once per horizon (`alpha_1d/3d/7d`, substituting that horizon's own `hit_rate_Nd`) and `alpha_trend` as the same 1-day formula's difference between the newer and older halves of the lookback window — a before/after split, not a fitted time-series model, in the same spirit as this codebase's other rule-based rolling metrics (the regime classifier, Markov-switching). Tier 1/2/3 cutoffs (`alpha_engine.TIER_1_THRESHOLD`/`TIER_2_THRESHOLD`) are heuristic, adjustable constants, not fitted thresholds.
- **`factor_drift_error` and `correlation_spike_accuracy` are documented proxies, not rigorous backtests:** a true factor-drift validation would need realized beta recomputation from live multi-asset returns, and a true correlation-spike backtest would need historical pairwise correlation matrices — both out of scope for a per-row metric here. Instead, `factor_drift_error` compares the predicted drift-score magnitude to the realized magnitude of the same asset's own move (a lightweight "did we anticipate roughly the right amount of movement" proxy), and `correlation_spike_accuracy` compares a predicted spike (`correlation_spike_prob > 0.5`) against an outsized single-day move relative to that asset's own realized volatility. Both are labeled as proxies in `metrics.py`'s own docstrings.
- **The volatility-model comparison panel is real, refit-on-demand, not persisted per model:** `Signal.volatility_forecast` is GARCH-only (see the Daily Intelligence pipeline). To compare it against EWMA and EGARCH, `metrics._alt_volatility_model_errors` refits both directly on the price history available *before* the signal's date (what would actually have been available at prediction time) each time `compute_and_store_metrics` runs, rather than adding two more forecast columns to `Signal`. It's a single point-in-time comparison (not a rolling series) to avoid refitting on every rolling-metrics call, and returns `None` for a model whenever there isn't enough pre-signal history to fit it (both need ≥20 return observations, same as their originals in `predictive.volatility_forecast`).
- **`portfolio_id` on both new tables isn't in the spec's literal column list**, added for the same reason `BrokerCredential.account_id` was added in Phase 4: every account-scoped resource needs it for `portfolio.service.require_account`'s 404-not-403 ownership check.
- **`GET /performance/metrics` isn't in the spec's literal endpoint list either** — added because the frontend dashboard's accuracy/regime/ML/volatility panels all need `signal_metrics` rows and nothing else exposes them, the same kind of small, justified addition as Phase 4's `/auth/me`.
- **A real, if minor, bug this turn's verification pass caught (unrelated to Phase 5 itself):** `tests/test_auth.py::test_jwt_rejects_tampered_token` tampered only the JWT's *last* character, which sometimes decodes back to the exact same signature bytes — a 32-byte HMAC-SHA256 signature base64url-encodes to 43 characters, and 256 isn't a multiple of 6, so the last character only carries 4 real bits with the rest unused padding. Fixed by tampering the signature's first character instead, which sits in a fully 6-bit-aligned group and reliably changes the decoded bytes.

**Dependency structure:** `ai` depends on `portfolio` (reads positions). `market_data` depends on `db` only for the sector lookup fallback. `analytics` depends on nothing but `numpy`/`pandas`. No service imports `ai`, `market_data`, or `analytics` from `portfolio`, so `portfolio` has zero outbound dependencies on the other three — it's the stable core.

**Where analytics + AI integrate later:** once `portfolio` positions and `market_data` prices are both available, a future orchestration layer (or the frontend) fetches positions from `/portfolio`, current prices from `/market_data`, computes returns, and posts them to `/analytics`. The `ai` service's `build_context()` is the seam for feeding that same data (plus analytics output) into a real LLM prompt — swap `generate_summary()` to call an LLM API with the context dict instead of the rule-based text builder.

## 2. Folder Structure

```
backend/
  alembic.ini
  requirements.txt
  pyproject.toml
  .env.example
  alembic/
    env.py
    script.py.mako
    versions/0001_initial.py
    versions/0002_price_history.py
    versions/0003_signals.py
    versions/0004_auth_and_multitenancy.py
    versions/0005_signal_performance.py
    versions/0006_weekly_reports.py
    versions/0007_optimization_results.py
    versions/0008_backtest_results.py
  app/
    main.py
    core/
      config.py
      logging.py
      exceptions.py
    auth/
      schemas.py
      security.py
      jwt.py
      service.py
      dependencies.py
      router.py
    db/
      base.py
      session.py
      types.py
      models/
        user.py
        account.py
        instrument.py
        position.py
        trade.py
        price_history.py
        signal.py
        signal_performance.py
        signal_metrics.py
        broker_credential.py
        weekly_report.py
        optimization_result.py
        backtest_result.py
    portfolio/
      schemas.py
      crud.py
      service.py
      holdings.py
      router.py
    market_data/
      schemas.py
      cache.py
      portfolio_series.py
      service.py
      router.py
      price_history_schemas.py
      price_history_service.py
    analytics/
      schemas.py
      service.py
      factors.py
      attribution.py
      optimization.py
      router.py
    alerts/
      schemas.py
      service.py
      router.py
    ai/
      schemas.py
      service.py
      router.py
    streaming/
      schemas.py
      connection_manager.py
      risk_engine.py
      ai_monitor.py
      market_stream.py
      router.py
    broker/
      schemas.py
      client.py
      service.py
      router.py
      background.py
      encryption.py
      credential_repository.py
    predictive/
      schemas.py
      utils.py
      volatility_forecast.py
      regime_detection.py
      factor_forecast.py
      stress_propagation.py
      ml_signals.py
      portfolio_risk_forecast.py
      insights.py
      router.py
    intelligence/
      schemas.py
      repository.py
      pipeline.py
      summary.py
      scheduler.py
      router.py
    performance/
      schemas.py
      repository.py
      realized_data.py
      evaluation_pipeline.py
      metrics.py
      alpha_engine.py
      ai_alpha_analyst.py
      scheduler.py
      router.py
    reports/
      schemas.py
      repository.py
      report_builder.py
      ai_weekly_analyst.py
      pdf_builder.py
      scheduler.py
      router.py
    optimization/
      schemas.py
      repository.py
      optimizer.py
      rebalance.py
      ai_allocation_analyst.py
      router.py
    live_data/
      tickers.py
      fetch_market_data.py
      ingest_helpers.py
      auth_session.py
      ingest_runner.py
      validation.py
      cli.py
      seed_portfolio.py
      router.py
    backtesting/
      walk_forward.py
      schemas.py
      repository.py
      router.py
      cli.py
    utils/
      csv_parser.py
      validators.py
  tests/
    conftest.py
    test_portfolio.py
    test_portfolio_position_recompute.py
    test_portfolio_holdings.py
    test_market_data.py
    test_analytics.py
    test_factors.py
    test_attribution.py
    test_optimization.py
    test_alerts.py
    test_ai_daily_briefing.py
    test_phase2_endpoints.py
    test_connection_manager.py
    test_streaming_risk_engine.py
    test_ai_live_monitor.py
    test_broker_sync.py
    test_streaming_endpoints.py
    test_market_stream.py
    test_predictive_volatility.py
    test_predictive_regime.py
    test_predictive_factors.py
    test_predictive_stress.py
    test_predictive_ml_signals.py
    test_predictive_portfolio_risk.py
    test_predictive_insights.py
    test_predictive_endpoints.py
    test_portfolio_series.py
    test_intelligence_repository.py
    test_intelligence_pipeline.py
    test_intelligence_summary.py
    test_intelligence_endpoints.py
    test_auth.py
    test_multi_tenant_isolation.py
    test_broker_credential_encryption.py
    test_performance_pipeline.py
    test_performance_metrics.py
    test_alpha_engine.py
    test_ai_alpha_analyst.py
    test_performance_endpoints.py
    test_report_builder.py
    test_report_scheduler.py
    test_weekly_report_storage.py
    test_ai_weekly_analyst.py
    test_pdf_builder.py
    test_reports_endpoints.py
    test_optimizer_core.py
    test_rebalancing_engine.py
    test_optimization_storage.py
    test_ai_allocation_analyst.py
    test_optimization_endpoints.py
    test_live_data_fetch.py
    test_live_data_ingest_helpers.py
    test_live_data_ingest_runner.py
    test_live_data_validation.py
    test_live_data_router.py
    test_walk_forward.py
    test_config.py
```

## 3. Integration Instructions

### Prerequisites
- Python 3.11+
- PostgreSQL running locally (or reachable) and Redis running locally (or reachable)

### Setup

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Edit `.env` with your real `DATABASE_URL` / `REDIS_URL` / market data credentials.

**Auth secrets — rotate these before any real deployment:** `JWT_SECRET_KEY` and `BROKER_ENCRYPTION_KEY` (in `app/core/config.py`) ship with dev-only default values so the app runs out of the box. `JWT_SECRET_KEY` can be any sufficiently random string (`python -c "import secrets; print(secrets.token_urlsafe(32))"`). `BROKER_ENCRYPTION_KEY` must be a valid Fernet key specifically — generate one with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` and set it via the environment, never hardcode it. Rotating `BROKER_ENCRYPTION_KEY` after credentials already exist in `broker_credentials` makes those rows undecryptable — rotate it only alongside re-connecting brokers, or write a one-off migration script that decrypts with the old key and re-encrypts with the new one.

### Database

Create the database, then run migrations:

```bash
alembic upgrade head
```

**Re-run this after every `git pull` (or after this codebase adds a new migration), not just on first setup.** A long-running local Postgres instance that was only ever migrated once will silently drift behind `alembic/versions/` as new tables get added — the app keeps running (existing tables still work), but any feature backed by a newer table fails. `alembic current` vs `alembic heads` shows whether you're behind. **The exact symptom this produces:** a real, reproducible bug hit during development — `weekly_reports`, `optimization_results`, and `backtest_results` (migrations `0006`–`0008`) were added to the codebase over the course of building those features, but never applied to the dev database actually being used to test them, since nothing re-ran `alembic upgrade head` after they were added. The result wasn't an obvious "table not found" error at the API layer — `POST /backtesting/run` returned a generic `500 {"detail": "Internal server error"}` after ~15–30 seconds (the real walk-forward computation ran to completion before the *persistence* step failed), and the browser's network tab showed it as `net::ERR_FAILED` rather than a clean HTTP 500. The actual cause only became visible by reproducing it directly against `SessionLocal()` outside the request/response cycle: `psycopg.errors.UndefinedTable: relation "backtest_results" does not exist`. Fixed by running `alembic upgrade head` (revision `0005` → `0008`) — all three pending migrations are purely additive (`create_table`, new indexes only), so this was a safe, non-destructive fix, but it's worth internalizing the general lesson: **a mid-request exception that leaves a Postgres transaction "aborted" makes every subsequent query on that same session fail with a confusing, unrelated-looking `InFailedSqlTransaction` error** — if you ever see that message, look for the *first* real exception in the same request/session, not the last one.

### Run the API

```bash
uvicorn app.main:app --reload
```

The API is served at `http://127.0.0.1:8000`. Interactive docs at `/docs`. Health check at `/health` (also checks real Postgres/Redis connectivity, not just "the process is alive" — see `database`/`redis` in the response). Prometheus metrics at `/metrics` (no auth, standard scrape convention) — real HTTP request counts/durations by method+route and background scheduler job outcomes (`stocknova_background_job_runs_total{job="alerts|intelligence|performance|reports|broker_sync", outcome="success|failure"}`), nothing fabricated or estimated. No Prometheus/Grafana server is deployed for this — the endpoint is a passive, always-safe data source; wiring an actual scraper on the VPS is a separate infra decision.

Logs are structured JSON on stdout (`app/core/logging.py`), one object per line (`timestamp`, `level`, `logger`, `message`, plus whatever a call site passed via `extra={...}` — e.g. every HTTP request logs `method`/`path`/`status_code`/`duration_ms`). `LOG_LEVEL` in `.env` controls verbosity.

### Routers

All routers are registered in `app/main.py` via `app.include_router(...)`. To add a new module, create its `router.py` with an `APIRouter(prefix=..., tags=[...])`, then import and `include_router` it in `main.py` — no other wiring needed. `auth_router` is registered first, before `portfolio_router`, since nothing else works without it.

### Requiring auth on a router

Two patterns, depending on whether the router's handlers need to know *which* user is calling:

- **Handler needs the user** (to scope a query, verify ownership, etc.): add `current_user: User = Depends(get_current_user)` as a parameter on each handler, and use `current_user.id` for filtering/ownership checks. This is what `portfolio`, `intelligence`, `ai`, and `broker` do.
- **Handler is stateless** (pure computation over the request body, no per-user data): add `dependencies=[Depends(get_current_user)]` to the router's own `APIRouter(...)` call instead — every route on it requires a valid token, but no handler signature changes. This is what `analytics`, `alerts`, `predictive`, and `market_data` do.

Either way, an unauthenticated or invalid-token request gets a 401 before the handler body ever runs.

### Multi-tenant data isolation

Every account-scoped resource now enforces `user_id` ownership. The pattern to follow for any new account-scoped endpoint: call `portfolio.service.require_account(db, account_id, current_user.id)` first — it raises a 404 `NotFoundError` (not 403) if the account doesn't exist *or* belongs to a different user, so a caller can't distinguish "not found" from "not yours." Never trust an `account_id`/`portfolio_id` path or query parameter without that check first.

### WebSocket auth

Same `get_current_user` check, but WebSocket routes take a `token: str | None = None` query parameter instead of reading an `Authorization` header (browsers can't set custom headers on the WS handshake). Call `get_current_user_ws(token, db)` in a `try`/`except UnauthorizedError`, and `await websocket.close(code=1008)` on failure *before* `await websocket.accept()`. All of `/ws/market`, `/ws/alerts`, `/ws/ai`, and `/ws/intelligence` follow this pattern — connect with `ws://.../ws/market?token=<access_token>`.

### WebSocket servers

WebSocket routes are declared the same way as REST ones (`@router.websocket("/ws/...")` in `app/streaming/router.py`), and that router is included in `main.py` exactly like any other. The three routes (`/ws/market`, `/ws/alerts`, `/ws/ai`) all go through the single `connection_manager` singleton (`app/streaming/connection_manager.py`) — to add a fourth channel, call `connection_manager.connect("<channel>", websocket)` / `.broadcast("<channel>", message)` from wherever the new event originates; no change to the manager itself is needed. The mock price feed and periodic broker sync are both started as `asyncio` background tasks inside `main.py`'s `lifespan` context manager (`market_stream.start()`, `asyncio.create_task(run_periodic_sync(...))`) and cancelled on shutdown.

**Important gotcha if you add a WebSocket route to an `APIRouter` that also has a `prefix`:** the prefix applies to `@router.websocket(...)` too, not just REST routes. `app/intelligence/router.py` has two `APIRouter` instances for exactly this reason — `router` (`prefix="/intelligence"`) for the REST endpoints, and a separate, unprefixed `ws_router` for `/ws/intelligence` — both included separately in `main.py`. Putting a `/ws/...` route on a prefixed router will silently mount it at `/<prefix>/ws/...` instead.

### Running streaming services

Streaming isn't a separate process — `uvicorn app.main:app --reload` starts everything, including the mock market tick loop, the periodic broker sync task, and the daily intelligence pipeline, via the `lifespan` handler. Nothing extra to run. To point the mock feed at a real vendor later, replace the body of `MarketStream.tick()` in `app/streaming/market_stream.py` (currently a `random.Random` random walk) with a real client call — the broadcast/risk/AI pipeline after it is unchanged.

### Registering the daily intelligence pipeline

`main.py`'s `lifespan` starts it exactly like the broker sync task: `asyncio.create_task(run_daily_pipeline_forever(settings.INTELLIGENCE_PIPELINE_INTERVAL_SECONDS))`, cancelled on shutdown. `run_daily_pipeline_forever` (in `app/intelligence/scheduler.py`) runs the pipeline once immediately, then sleeps for the configured interval (default 86400s = 24h) before running again — so on a fresh `uvicorn` start it fires right away rather than waiting a full day. Its **first** run will find no signals to produce until two real conditions are met: an account holds a position, and that position's symbol has at least `MIN_HISTORY_LENGTH` (35) days of ingested `PriceHistory` — see `app/live_data` for how to ingest that. Until then it logs a warning and returns `[]` gracefully. Use `POST /intelligence/run_now` once both are true to trigger a run on demand rather than waiting for the next scheduled interval.

### Testing the daily pipeline manually

```bash
# 1. Start the backend
uvicorn app.main:app --reload

# 2. Register/log in and create an account if you don't have one (see the Auth section below for tokens)
curl -X POST http://127.0.0.1:8000/portfolio/accounts -H "Authorization: Bearer <access_token>" -H "Content-Type: application/json" -d "{\"name\": \"Main\"}"

# 3. Buy something in that account, and ingest real price history for it (35+ days) —
#    the pipeline now needs both a real holding and real ingested history for that
#    symbol; see app/live_data's own manual-testing section for the ingestion step.
curl -X POST http://127.0.0.1:8000/portfolio/trades -H "Authorization: Bearer <access_token>" -H "Content-Type: application/json" -d "{\"account_id\": 1, \"symbol\": \"AAPL\", \"trade_type\": \"BUY\", \"quantity\": 10, \"price\": 150.0, \"fee\": 0.0, \"trade_date\": \"2026-01-01T00:00:00\"}"
python -m app.live_data.cli ingest_all

# 4. Trigger the pipeline on demand (scoped to your own accounts only)
curl -X POST http://127.0.0.1:8000/intelligence/run_now -H "Authorization: Bearer <access_token>"

# 5. Read back today's signals for that account (use the id returned in step 2)
curl "http://127.0.0.1:8000/intelligence/today?portfolio_id=1" -H "Authorization: Bearer <access_token>"
curl "http://127.0.0.1:8000/intelligence/history?portfolio_id=1" -H "Authorization: Bearer <access_token>"
curl "http://127.0.0.1:8000/ai/daily_intelligence?portfolio_id=1" -H "Authorization: Bearer <access_token>"

# 6. Watch the "daily_signals_ready" event fire on the WebSocket channel
python -c "
import asyncio, websockets
async def main():
    async with websockets.connect('ws://127.0.0.1:8000/ws/intelligence?token=<access_token>') as ws:
        print(await ws.recv())  # initial {'type': 'snapshot'}
        print(await ws.recv())  # 'daily_signals_ready' once a run_now/scheduled run completes
asyncio.run(main())
"
```

### Registering the signal evaluation pipeline

Registered exactly like the daily intelligence pipeline: `main.py`'s `lifespan` starts `asyncio.create_task(run_evaluation_pipeline_forever(settings.EVALUATION_PIPELINE_INTERVAL_SECONDS))` (default 86400s = 24h), cancelled on shutdown, and fires once immediately on a fresh `uvicorn` start. `run_evaluation_pipeline_forever` (in `app/performance/scheduler.py`) calls `EvaluationPipeline.run()` with no `user_id` — evaluating every user's pending signals — and broadcasts `signal_performance_ready` on the `"performance"` WebSocket channel afterward, mirroring `intelligence.scheduler.run_daily_pipeline_forever` exactly. Use `POST /performance/run_now` to trigger an on-demand, caller-scoped run rather than waiting for the next scheduled interval.

### Testing signal evaluation and alpha scoring manually

The evaluation pipeline needs two things before it can produce anything: a `Signal` row (from the daily intelligence pipeline — see its own manual-testing section above) dated in the past, and `PriceHistory` rows for that asset covering the days that follow it.

```bash
# 1. Ingest price history for the days after a signal's date (adjust dates to be
#    after whatever date your daily-intelligence signals actually landed on)
curl -X POST http://127.0.0.1:8000/market_data/price_history/ingest -H "Authorization: Bearer <access_token>" -F "file=@prices.csv"

# 2. Trigger the evaluation pipeline for your own signals
curl -X POST http://127.0.0.1:8000/performance/run_now -H "Authorization: Bearer <access_token>"

# 3. Read back today's evaluated performance and the alpha rankings
curl "http://127.0.0.1:8000/performance/today?portfolio_id=1" -H "Authorization: Bearer <access_token>"
curl "http://127.0.0.1:8000/performance/history?portfolio_id=1" -H "Authorization: Bearer <access_token>"
curl "http://127.0.0.1:8000/performance/metrics?portfolio_id=1" -H "Authorization: Bearer <access_token>"
curl "http://127.0.0.1:8000/performance/alpha?portfolio_id=1" -H "Authorization: Bearer <access_token>"
curl "http://127.0.0.1:8000/ai/alpha_analyst?portfolio_id=1" -H "Authorization: Bearer <access_token>"

# 4. Watch the "signal_performance_ready" event fire on the WebSocket channel
python -c "
import asyncio, websockets
async def main():
    async with websockets.connect('ws://127.0.0.1:8000/ws/performance?token=<access_token>') as ws:
        print(await ws.recv())  # initial {'type': 'snapshot'}
        print(await ws.recv())  # 'signal_performance_ready' once a run_now/scheduled run completes
asyncio.run(main())
"
```

Example `prices.csv` (same format as Phase 2's price-history ingestion):

```csv
symbol,date,close
AAPL,2026-01-01,100.0
AAPL,2026-01-02,102.0
AAPL,2026-01-03,103.0
AAPL,2026-01-07,106.0
```

### Registering the weekly report scheduler

Registered the same way as the other background jobs: `main.py`'s `lifespan` starts `asyncio.create_task(run_weekly_report_scheduler_forever())`, cancelled on shutdown. Unlike `intelligence`/`performance`'s fixed-interval loops, this one is calendar-aware: `reports.scheduler.seconds_until_next_run()` computes exactly how long until the next Sunday 23:00 UTC and the task sleeps that long before running (and recomputes for the following Sunday afterward) — so on a fresh `uvicorn` start, nothing happens immediately; use `POST /reports/run_now` to generate a report on demand rather than waiting for the real Sunday deadline.

### Testing the weekly report scheduler

Since the scheduler sleeps until a real calendar date, don't wait for it in dev — call the underlying functions directly instead:

```bash
python -c "
import asyncio
from app.reports.scheduler import run_weekly_reports_once
print(asyncio.run(run_weekly_reports_once()))  # generates + stores a report for every account, prints the count
"
```

To sanity-check the calendar math itself without running the full pipeline:

```bash
python -c "
from datetime import datetime, timezone
from app.reports.scheduler import seconds_until_next_run
print(seconds_until_next_run(datetime.now(timezone.utc)) / 3600, 'hours until next Sunday 23:00 UTC')
"
```

### Testing weekly report generation manually

A meaningful report needs: open positions (for weekly returns), `PriceHistory` covering the week (for weekly returns), and at least a few days of daily-intelligence `Signal` rows within that week (for regime/volatility/factor-drift/signal-performance sections) — see the Daily Intelligence and Phase 5 sections above for how to generate those. With that in place:

```bash
# 1. Trigger report generation for your own accounts
curl -X POST http://127.0.0.1:8000/reports/run_now -H "Authorization: Bearer <access_token>"

# 2. Read back the latest report and its history
curl "http://127.0.0.1:8000/reports/latest?portfolio_id=1" -H "Authorization: Bearer <access_token>"
curl "http://127.0.0.1:8000/reports/history?portfolio_id=1" -H "Authorization: Bearer <access_token>"

# 3. Read the AI weekly narrative directly
curl "http://127.0.0.1:8000/ai/weekly_report?portfolio_id=1" -H "Authorization: Bearer <access_token>"

# 4. Download the PDF version (backend-only per the Phase 6 spec — no frontend button)
curl "http://127.0.0.1:8000/reports/latest/pdf?portfolio_id=1" -H "Authorization: Bearer <access_token>" --output weekly-report.pdf

# 5. Watch the "weekly_report_ready" event fire on the WebSocket channel
python -c "
import asyncio, websockets
async def main():
    async with websockets.connect('ws://127.0.0.1:8000/ws/reports?token=<access_token>') as ws:
        print(await ws.recv())  # initial {'type': 'snapshot'}
        print(await ws.recv())  # 'weekly_report_ready' once a run_now/scheduled run completes
asyncio.run(main())
"
```

### Weekly report JSON schema

`report_json` (and the `report` field in every `/reports/*` response) has this shape — every leaf is `None`/empty rather than fabricated when there isn't enough persisted data to compute it:

```json
{
  "portfolio_id": 1,
  "week_start": "2026-01-05",
  "week_end": "2026-01-11",
  "holdings": [{"asset": "AAPL", "weight": 1500.0, "weekly_return": 0.03}],
  "summary": {
    "total_return": 0.021, "previous_week_return": -0.01,
    "volatility_forecast_avg": 0.22, "volatility_change": 0.02,
    "dominant_regime": "risk-on", "alpha_score_avg": 0.41, "alpha_score_change": 0.05
  },
  "contributors": {
    "top": [{"asset": "AAPL", "contribution": 0.02}],
    "bottom": [{"asset": "MSFT", "contribution": -0.015}]
  },
  "signal_performance": {"hit_rate": 0.65, "alpha": 0.02, "ml_precision": 0.7, "ml_recall": 0.55, "sample_size": 14},
  "risk_and_regime": {
    "regime_history": [{"date": "2026-01-05", "regime": "risk-on"}],
    "regime_transitions": [{"date": "2026-01-08", "from": "risk-on", "to": "risk-off"}],
    "stress_events": 2, "correlation_spike_events": 1,
    "expected_drawdown_avg": -0.06, "expected_drawdown_change": 0.01
  },
  "factor_drift": {"average_drift_score": 0.12, "drift_by_asset": {"AAPL": 0.1, "MSFT": 0.14}},
  "alpha_rankings": [{"asset": "AAPL", "alpha_1d": 0.5, "alpha_3d": 0.4, "alpha_7d": 0.3, "alpha_trend": 0.05, "tier": "Tier 1 (High Alpha)", "sample_size": 12}],
  "generated_at": "2026-01-11T23:00:00.123456+00:00",
  "ai_analysis": {
    "narrative_summary": "Portfolio gained 2.10% over the week. ...",
    "key_insights": ["Portfolio gained 2.10% over the week.", "..."],
    "recommended_actions": ["Review MSFT, the week's weakest contributor."],
    "regime_outlook": "Portfolio spent the week predominantly in a 'risk-on' regime. 1 regime transition(s) were observed.",
    "risk_commentary": "2 stress event(s) and 1 correlation spike(s) flagged.",
    "top_three_this_week": ["Portfolio +2.10% for the week.", "AAPL was the top contributor.", "AAPL remain Tier 1 (high alpha) signal(s)."]
  }
}
```

`alpha_rankings` is exactly `performance.alpha_engine.rank_signals()`'s output (Phase 5) — reused as-is rather than recomputed. `signal_performance` and `summary.alpha_score_*` are deliberately scoped to *this week's* `SignalPerformance` rows only, not the 90-day rolling window `/performance/alpha` uses — see the design notes above.

### PDF generation

`pdf_builder.generate_weekly_report_pdf(report: dict) -> bytes` takes exactly the dict shape above and renders a multi-section, text-only PDF (title, Weekly Summary, Top/Bottom Contributors, Signal Performance, Risk & Regime, Factor Drift, AI Weekly Analyst) via `fpdf2`. It's called once per report generation (inside `run_now` and the scheduler) and the resulting bytes are stored in `weekly_reports.pdf_blob`; `GET /reports/latest/pdf` serves that stored blob directly rather than re-rendering on every request. There is deliberately no frontend download button for this (see the Phase 6 spec) — fetch it directly via `curl`/a browser pointed at the authenticated endpoint, or build your own client against it.

### Running portfolio optimization manually

A meaningful optimization needs open positions with ingested `PriceHistory` (for expected returns/covariance) — signals/alpha data are optional and simply produce a plainer result (no ML tilt, no factor exposure, neutral regime) when absent, rather than blocking the run.

```bash
# 1. Run an optimization (defaults to mean_variance with no extra constraints)
curl -X POST http://127.0.0.1:8000/optimization/run -H "Authorization: Bearer <access_token>" -H "Content-Type: application/json" -d "{\"portfolio_id\": 1}"

# 2. Try a different method with constraints
curl -X POST http://127.0.0.1:8000/optimization/run -H "Authorization: Bearer <access_token>" -H "Content-Type: application/json" -d "{\"portfolio_id\": 1, \"method\": \"risk_parity\", \"constraints\": {\"max_weight\": 0.4, \"cash_buffer\": 0.05}}"

# 3. Read back the latest result and history
curl "http://127.0.0.1:8000/optimization/latest?portfolio_id=1" -H "Authorization: Bearer <access_token>"
curl "http://127.0.0.1:8000/optimization/history?portfolio_id=1" -H "Authorization: Bearer <access_token>"

# 4. Read the AI allocation narrative
curl "http://127.0.0.1:8000/ai/allocation_analyst?portfolio_id=1" -H "Authorization: Bearer <access_token>"
```

Valid `method` values: `mean_variance`, `risk_parity`, `factor_aware`, `regime_aware`, `ml_enhanced`. Valid `constraints` fields: `max_weight`, `sector_caps`, `turnover_limit`, `risk_target`, `cash_buffer`, `target_market_beta` (the last only affects `factor_aware`). One result is stored per (user, portfolio, day) — running again the same day updates it in place rather than creating a second row.

### Testing rebalancing

`RebalancingEngine` is a pure function, easy to check in isolation without a server running:

```bash
python -c "
from app.optimization.rebalance import RebalancingEngine
plan = RebalancingEngine().compute_plan({'AAPL': 0.7, 'MSFT': 0.3}, {'AAPL': 0.5, 'MSFT': 0.5}, portfolio_value=10000)
print(plan)
"
```

Every `POST /optimization/run` response also includes the rebalance plan computed against the account's *actual* current weights — see the `rebalance` field in the response, or the Rebalancing panel on the frontend dashboard.

### Phase 0 — running live data ingestion

Two ways to run it: the standalone CLI (talks to a *running, deployed* backend over real HTTP) or the frontend's Data Validation page (calls the in-process `/live_data` API directly). Both end up calling the same underlying logic.

**Via the CLI** (from the `backend/` directory, with the backend already running separately via `uvicorn app.main:app`):

```bash
# Fetch-only — no backend needed, just prints what Yahoo Finance returns
python -m app.live_data.cli fetch_all

# Fetch + ingest into the running backend (needs a real login)
$env:STOCKNOVA_EMAIL = "you@example.com"
$env:STOCKNOVA_PASSWORD = "YourPassword123"
python -m app.live_data.cli ingest_all

# Validate what actually made it into PriceHistory
python -m app.live_data.cli validate_all
```

`STOCKNOVA_API_BASE_URL` defaults to `http://127.0.0.1:8000`; set it if your backend runs elsewhere. Add `--range 2y` (or `5y`, `max`, ...) to `fetch_all`/`ingest_all` for more history per symbol (default `1y`).

**Via the frontend:** open `/data-validation` and click "Run Ingestion" — this calls `POST /live_data/run_ingestion` directly against the backend process serving the page, no separate CLI login needed (the page is already authenticated).

**Via curl**, if you want to trigger it without either:

```bash
curl -X POST http://127.0.0.1:8000/live_data/run_ingestion -H "Authorization: Bearer <access_token>" -H "Content-Type: application/json" -d "{}"
curl http://127.0.0.1:8000/live_data/status -H "Authorization: Bearer <access_token>"
```

An empty `{}` body (or omitting `symbols`) runs the full default `TICKER_UNIVERSE`; pass `{"symbols": ["AAPL", "MSFT"]}` to scope it.

### Validating ingested data

`validate_all` (CLI) or `GET /live_data/status` (API) both check, per ticker: date continuity (business days for normal symbols, every calendar day for `-USD`-suffixed ones — see the design notes above), no negative or zero close prices, and no missing date/close fields. The CLI prints a human-readable report per symbol and exits non-zero if anything failed:

```bash
python -m app.live_data.cli validate_all
```

### Extending the ticker universe

Edit `TICKER_UNIVERSE` in `app/live_data/tickers.py` — nothing else needs to change, since every function in this package takes `symbols` as a parameter rather than hardcoding the list internally. If the new symbol trades every calendar day (another crypto pair, say), it's picked up automatically by the existing `-USD` suffix check in `is_continuously_traded`; for a differently-named continuously-traded symbol, add it to `CONTINUOUSLY_TRADED_SUFFIXES` or extend the check.

**Now deliberately spans four of the five real sectors `sector_classification.py` knows how to classify** (two well-known symbols each — Financials, Industrials/Manufacturing, Consumer Staples/FMCG, Smaller-Cap — alongside the original tech/index/crypto set), not just Technology. Found live on a real deployment: a fresh account only had the original 7-symbol universe ingested (3 of which classify as Technology), so anything needing 2+ sectors — Model Portfolio Builder's sector screening in particular — had nothing to work with beyond a single sector. An ordinary "Run Ingestion" click now produces a genuinely multi-sector universe without needing the separate 50-stock `seed_portfolio.py` script. `TSLA` stays deliberately unclassified — this taxonomy has no real "automotive" sector, and force-fitting it into an existing one would be a fabricated classification, not a discovered one.

### Seeding a diverse 50-stock test portfolio

For testing anything that benefits from real cross-sector diversity (the six predictive pages' "My Holdings" mode, Portfolio Optimization's sector caps, Factor Forecast's PCA) rather than the 2-7 symbols most fixtures use:

```bash
python -m app.live_data.seed_portfolio
```

Reads/writes the database directly (like `app.backtesting.cli`) — no running backend/HTTP login required, unlike `cli.py ingest_all`. Fetches real Yahoo Finance data for 50 real tickers across five sectors, ingests it, and creates (or reuses) a test user + account with a roughly equal dollar position in each symbol. Takes a few minutes (50 real HTTP calls, rate-limited). See `app/live_data/seed_portfolio.py`'s module docstring or the design note above for the full symbol list, the default login it creates (`seed.portfolio.tester@gmail.com` / `SeedTest1234` — change `--email`/`--password` if you don't want that default), and why it isn't covered by the automated test suite. Safe to re-run — it reuses the same user/account rather than duplicating them.

**Sector classification is real but wasn't persisted before now.** The seed script's five-sector grouping (`SECTOR_TICKERS`, now in `app/live_data/sector_classification.py`) always existed as a Python dict, but nothing ever wrote it onto `Instrument.sector` in the database — `get_or_create_instrument` never took a sector argument, and `market_data.service.get_sector`'s external lookup returns a value to the caller without persisting it either. That meant every instrument, including the 50-stock seed universe, had `sector = NULL` in the database despite the seed script's own "5 sectors" framing — a real gap, found while building the Model Portfolio Builder below, which needs to *query* by sector rather than just display it. `seed_portfolio.py` now calls `backfill_sector_classification()` after ingesting, so a fresh seed run persists sectors automatically. An account seeded before this fix needs a one-time backfill to get real sector data without re-running the multi-minute Yahoo fetch:

```bash
python -m app.live_data.sector_classification
```

Idempotent and additive-only — it only sets `Instrument.sector` where it's currently `NULL` and the symbol matches the known list; it never overwrites a sector set some other way.

### Running Phase 0 end-to-end

```bash
# 1. Start the backend
uvicorn app.main:app --reload

# 2. Register a user if you don't have one (see the Phase 4 Auth section above)
curl -X POST http://127.0.0.1:8000/auth/register -H "Content-Type: application/json" -d "{\"email\": \"you@example.com\", \"password\": \"YourPassword123\"}"

# 3. Ingest the full ticker universe
$env:STOCKNOVA_EMAIL = "you@example.com"
$env:STOCKNOVA_PASSWORD = "YourPassword123"
python -m app.live_data.cli ingest_all

# 4. Validate it landed correctly
python -m app.live_data.cli validate_all

# 5. Everything built on top of PriceHistory in earlier phases (Phase 5's
#    evaluation pipeline, Phase 6's weekly reports, Phase 7's optimizer) now has
#    real price data to work with instead of requiring a manual CSV upload.
```

### Running the walk-forward signal backtest

Requires real ingested `PriceHistory` (see the live-data section above) — the more history ingested, the more meaningful the result. Reads directly from the database; no running backend/HTTP server needed.

```bash
python -m app.backtesting.cli run
python -m app.backtesting.cli run --symbols AAPL,MSFT --model random_forest
python -m app.backtesting.cli run --output backtest_results.json
```

This retrains the model once per day tested (a real walk-forward backtest, not a single train/test split — see the design notes above for why that distinction matters), so it can take a few minutes against a couple of years of history across the full ticker universe. See the design notes above for what an actual run against 2 years of real data found — it's worth reading before treating any "alpha score" elsewhere in this app as validated.

### Production deployment (Docker)

`docker-compose.yml` (project root, one level above `backend/`) wires up Postgres, Redis, the backend (migrated via `alembic upgrade head` before `uvicorn` starts), and the frontend. Copy the root `.env.example` to `.env` and fill in real, unique values for `JWT_SECRET_KEY`/`BROKER_ENCRYPTION_KEY` first — `docker-compose.yml` refuses to start the backend container at all without them set (`${VAR:?message}` syntax), and the backend itself refuses to start with `ENV=production` if either is left at its checked-in dev default (see the `core` design note above; both refusals were re-confirmed live below).

```bash
cd ..   # project root, alongside docker-compose.yml
cp .env.example .env
# edit .env: set JWT_SECRET_KEY and BROKER_ENCRYPTION_KEY to real generated values,
# and ANTHROPIC_API_KEY if you want Company Overview / Model Portfolio narration /
# the Onboarding Assistant's Q&A to work (all three degrade to a clear error, not
# fake content, if it's left blank)
docker compose up --build
```

The backend's own multi-stage `Dockerfile` installs from `requirements.txt` in a builder stage (with `gcc`/`libpq-dev` for anything needing a source build) and copies only the installed packages into a slim final image running as a non-root user, with a `/health`-based `HEALTHCHECK`. The frontend's `Dockerfile` builds the static Vite bundle with Node, then serves it with nginx (`nginx.conf` handles React Router's client-side routing by falling back to `index.html`) — no Node runtime ships in the final image.

**Deployment-readiness pass — what's now actually verified, and what still isn't.** The Docker daemon isn't available in this development environment (confirmed: `docker info` can't reach the Linux engine), so the images themselves still haven't been build-verified here — `.github/workflows/ci.yml` now has a `docker-build` job that builds both Dockerfiles and validates `docker compose config` on every push/PR (GitHub-hosted runners have a working Docker daemon; this sandbox doesn't), so that gap closes automatically the first time this is pushed. What *could* be verified directly against the same real local PostgreSQL/Redis this whole project has been developed against:
- **The full Alembic migration chain, run for real against a brand-new database** (not the SQLite-in-memory the test suite uses): `alembic upgrade head` against a freshly created, completely empty Postgres database applied all 8 migrations (`0001` through `0008`) cleanly, exit code 0 — the exact command `docker-compose.yml`'s backend container runs before `uvicorn` starts.
- **A full app boot against that same fresh, empty database**: started `uvicorn` for real, then `GET /health` returned `200 {"status": "ok", ...}`, `POST /auth/register` + `GET /onboarding/guides` returned all 8 real module guides, and `GET /model_portfolio/sectors` correctly returned an empty list (no instruments exist yet on a brand-new database — the right answer, not an error).
- **The `ENV=production` dev-secret guard**, re-triggered live: importing the settings module with `ENV=production` and the checked-in default `JWT_SECRET_KEY` raises immediately, with the exact intended message, before the app can start.

Two real, if minor, fixes made during this pass: `docker-compose.yml`'s `version: "3.9"` key is obsolete on current Compose and was removed (it only produced a warning, but a clean one is worth having); `backend/.dockerignore` referenced a `_verify_backtest.py` scratch file that no longer exists, removed as stale.

**One real thing worth deciding before an actual internet-facing deployment** (not changed here, since it's a genuine tradeoff, not a bug): `docker-compose.yml` publishes Postgres (`5432`) and Redis (`6379`) to the host for local `psql`/debugging convenience. The backend reaches both over the internal Compose network regardless (by service name, not `localhost`), so on a real internet-facing host, remove those two `ports:` blocks (or firewall those ports) so the database and cache aren't reachable from outside the machine at all.

**New in this pass:** `requirements.txt` gained `yfinance` (Model Portfolio Builder's real market-cap/dividend/P/E data) — pure Python, no extra system packages needed in the Dockerfile, but it does mean the backend container needs real outbound internet access at runtime (same requirement `fetch_market_data.py`'s Yahoo chart calls already had).

### TLS / reverse proxy

Neither `docker-compose.yml` service terminates TLS — the frontend's nginx serves plain HTTP on `8180`, the backend's uvicorn on `8100`/`8000`. That's fine behind a reverse proxy that does terminate TLS in front of them; it's not fine exposed directly to the internet, especially since `POST /broker/connect` accepts real broker API credentials (see `app.broker.router._require_https`, which refuses that endpoint unless it can tell the connection is HTTPS — see below).

Two straightforward options, either terminating TLS and proxying to `127.0.0.1:8180` (frontend) and `127.0.0.1:8100` (backend):

- **Caddy** (simplest — automatic cert issuance/renewal via Let's Encrypt, provided DNS for the domain points at this host):
  ```
  your-domain.example {
      reverse_proxy /api/* 127.0.0.1:8100
      reverse_proxy /* 127.0.0.1:8180
  }
  ```
  Caddy sets `X-Forwarded-Proto: https` on the proxied request automatically.
- **nginx + certbot**: a standard `proxy_pass` server block to the same two upstreams, with `proxy_set_header X-Forwarded-Proto $scheme;` set explicitly (nginx does not add this header on its own).

**`STOCKNOVA_ALLOW_INSECURE_BROKER`** (`app/core/config.py`, default `False`) is the only way to bypass the HTTPS check on `/broker/connect`, meant strictly for local development against plain `http://localhost` where there's no proxy at all. Never set it in a real deployment — if you lack DNS control for a public cert yet, put the app behind Caddy/nginx on an internal domain or IP with a self-signed/internal CA cert rather than disabling the check.

Broker credentials are never logged: `app/broker/service.py`/`encryption.py` pass `BrokerCredentials` straight to Fernet encryption before persisting, and no request/response logging middleware in this codebase logs request bodies.

### Connecting to PostgreSQL + Redis

Both are configured entirely through `.env` / `app/core/config.py`:
- `DATABASE_URL` — SQLAlchemy connection string using the psycopg3 driver, e.g. `postgresql+psycopg://user:pass@host:5432/dbname`
- `REDIS_URL` — e.g. `redis://host:6379/0`

No code changes are needed to point at different instances — just update `.env`.

### Auth — register, log in, and call a protected endpoint

```bash
# 1. Register
curl -X POST http://127.0.0.1:8000/auth/register -H "Content-Type: application/json" -d "{\"email\": \"me@example.com\", \"password\": \"Passw0rd1\"}"

# 2. Log in (or reuse the tokens from step 1) and grab the access_token
curl -X POST http://127.0.0.1:8000/auth/login -H "Content-Type: application/json" -d "{\"email\": \"me@example.com\", \"password\": \"Passw0rd1\"}"

# 3. Call any endpoint with the access token
curl http://127.0.0.1:8000/portfolio/accounts -H "Authorization: Bearer <access_token>"

# 4. Refresh once the access token expires (default 15 minutes)
curl -X POST http://127.0.0.1:8000/auth/refresh -H "Content-Type: application/json" -d "{\"refresh_token\": \"<refresh_token>\"}"

# 5. Fetch the current user's profile
curl http://127.0.0.1:8000/auth/me -H "Authorization: Bearer <access_token>"
```

### Testing multi-tenant isolation manually

Register two users, create an account under each, and confirm neither can see or modify the other's data:

```bash
curl -X POST http://127.0.0.1:8000/auth/register -H "Content-Type: application/json" -d "{\"email\": \"alice@example.com\", \"password\": \"Passw0rd1\"}"
curl -X POST http://127.0.0.1:8000/auth/register -H "Content-Type: application/json" -d "{\"email\": \"bob@example.com\", \"password\": \"Passw0rd1\"}"

# Create an account as Alice, note its id
curl -X POST http://127.0.0.1:8000/portfolio/accounts -H "Authorization: Bearer <alice_access_token>" -H "Content-Type: application/json" -d "{\"name\": \"Main\"}"

# Bob tries to read Alice's account by id — expect 404, not 403 (see "404, not 403" note above)
curl http://127.0.0.1:8000/portfolio/accounts/<alice_account_id> -H "Authorization: Bearer <bob_access_token>"

# Bob can create his own account with the same name — expect success (uniqueness is per-user now)
curl -X POST http://127.0.0.1:8000/portfolio/accounts -H "Authorization: Bearer <bob_access_token>" -H "Content-Type: application/json" -d "{\"name\": \"Main\"}"
```

### Testing endpoints manually

```bash
curl -X POST http://127.0.0.1:8000/portfolio/accounts -H "Authorization: Bearer <access_token>" -H "Content-Type: application/json" -d "{\"name\": \"Main\"}"
curl http://127.0.0.1:8000/portfolio/accounts -H "Authorization: Bearer <access_token>"
curl -X POST http://127.0.0.1:8000/portfolio/ingest/csv -H "Authorization: Bearer <access_token>" -F "file=@trades.csv"
curl -X POST http://127.0.0.1:8000/analytics/volatility -H "Authorization: Bearer <access_token>" -H "Content-Type: application/json" -d "{\"prices\": [100, 102, 101, 105]}"
curl -X POST http://127.0.0.1:8000/ai/summary/1 -H "Authorization: Bearer <access_token>"

# Phase 2 (add -H "Authorization: Bearer <access_token>" to each — omitted below for brevity, required since Phase 4)
curl -X POST http://127.0.0.1:8000/analytics/factors -H "Content-Type: application/json" -d "{\"instrument_returns\": {\"AAPL\": [0.01,0.02,-0.01,0.03,0.0,0.015,-0.02,0.01]}, \"weights\": {\"AAPL\": 100}}"
curl -X POST http://127.0.0.1:8000/analytics/attribution -H "Content-Type: application/json" -d "{\"start_prices\": {\"AAPL\": 150}, \"end_prices\": {\"AAPL\": 165}, \"start_weights\": {\"AAPL\": 100}}"
curl -X POST http://127.0.0.1:8000/analytics/optimize -H "Content-Type: application/json" -d "{\"returns\": {\"AAPL\": [0.01,0.02,-0.01], \"MSFT\": [0.02,0.01,-0.02]}, \"objective\": \"min_variance\"}"
curl -X POST http://127.0.0.1:8000/alerts -H "Content-Type: application/json" -d "{\"weights\": {\"AAPL\": 0.4}}"
curl -X POST http://127.0.0.1:8000/ai/daily_briefing -H "Content-Type: application/json" -d "{\"account_id\": 1, \"volatility\": 0.25, \"previous_volatility\": 0.2}"
curl -X POST http://127.0.0.1:8000/market_data/price_history/ingest -F "file=@prices.csv"

# Phase 3
curl -X POST http://127.0.0.1:8000/broker/connect -H "Content-Type: application/json" -d "{\"account_id\": 1, \"credentials\": {\"api_key\": \"key\", \"api_secret\": \"secret\"}}"
curl -X POST http://127.0.0.1:8000/broker/sync_positions -H "Content-Type: application/json" -d "{\"account_id\": 1}"
curl http://127.0.0.1:8000/ai/live_monitor
```

**Every endpoint above requires `-H "Authorization: Bearer <access_token>"` as of Phase 4** — omitted from the Phase 2/3 examples to keep them matching their original form; see the "Auth — register, log in, and call a protected endpoint" section above for how to get a token. A request without one now gets a 401, not the response shown when these examples were first written.

WebSocket routes (`/ws/market`, `/ws/alerts`, `/ws/ai`, `/ws/intelligence`) aren't HTTP, and can't send an `Authorization` header — pass the access token as a `?token=` query parameter instead. Test with a WS client, e.g. Python's `websockets` package:

```bash
python -c "
import asyncio, websockets
async def main():
    async with websockets.connect('ws://127.0.0.1:8000/ws/market?token=<access_token>') as ws:
        print(await ws.recv())
asyncio.run(main())
"
```

A connection with a missing or invalid token is closed with code 1008 (policy violation) before it receives anything.

### Predictive endpoints

```bash
curl -X POST http://127.0.0.1:8000/predict/volatility -H "Authorization: Bearer <access_token>" -H "Content-Type: application/json" -d "{\"prices\": [100,101,99,102,103,101,98,97,99,100,102,104,103,105,104,106,105,107,106,108,109,108,110,111,110,112,113,112,114,115]}"
curl -X POST http://127.0.0.1:8000/predict/regime -H "Authorization: Bearer <access_token>" -H "Content-Type: application/json" -d "{\"prices\": [...30+ prices...]}"
curl -X POST http://127.0.0.1:8000/predict/factors -H "Authorization: Bearer <access_token>" -H "Content-Type: application/json" -d "{\"instrument_returns\": {\"AAPL\": [...]}, \"factor_returns\": {\"market\": [...]}}"
curl -X POST http://127.0.0.1:8000/predict/stress -H "Authorization: Bearer <access_token>" -H "Content-Type: application/json" -d "{\"returns_by_symbol\": {\"AAPL\": [...], \"MSFT\": [...]}, \"weights\": {\"AAPL\": 0.5, \"MSFT\": 0.5}, \"shock_symbol\": \"AAPL\", \"shock_pct\": -0.1}"
curl -X POST http://127.0.0.1:8000/predict/signals -H "Authorization: Bearer <access_token>" -H "Content-Type: application/json" -d "{\"prices\": [...30+ prices...]}"
curl -X POST http://127.0.0.1:8000/predict/portfolio_risk -H "Authorization: Bearer <access_token>" -H "Content-Type: application/json" -d "{\"returns_by_symbol\": {\"AAPL\": [...], \"MSFT\": [...]}, \"weights\": {\"AAPL\": 0.6, \"MSFT\": 0.4}}"
curl -X POST http://127.0.0.1:8000/ai/predictive_insights -H "Authorization: Bearer <access_token>" -H "Content-Type: application/json" -d "{\"regime_label\": \"risk-off\", \"probability_down\": 0.7}"
```

### Wiring predictive engines into existing analytics

Every `predictive` function is a plain Python function over numpy arrays/lists — no FastAPI, no DB. To feed it real portfolio data instead of hand-typed arrays: fetch positions from `/portfolio/positions` and price history from `/market_data/price_history/{symbol}`, compute returns client-side (or in a future orchestration layer), and pass those into the `/predict/*` request bodies. `portfolio_risk_forecast.forward_factor_exposures()` already calls into `factor_forecast.rolling_betas`/`forecast_beta_drift` directly — that's the pattern to follow for composing two predictive modules together; there's no separate "integration" step beyond a normal Python import.

### How to run an ML training pipeline instead of training per request

`ml_signals.train_and_predict_direction()` currently fits a fresh scikit-learn model on every call. To move to a scheduled pipeline: (1) extract the `_engineer_features` + `model.fit(...)` calls into a standalone script that loads a longer price history and saves the fitted model with `joblib.dump(model, "model.joblib")`; (2) run that script on a schedule (cron, or an `asyncio` background task started in `main.py`'s `lifespan`, the same way `broker.background.run_periodic_sync` runs periodically); (3) change `train_and_predict_direction` to `joblib.load(...)` the persisted model and just call `.predict_proba()` on freshly engineered features from the request, instead of calling `.fit()` every time.

### Company Overview (real LLM call, not a template)

Every other `app.ai` module (`service.py`'s daily briefing/summary, `optimization/ai_allocation_analyst.py`, `reports/ai_weekly_analyst.py`, `performance/ai_alpha_analyst.py`) is deliberately template-based — turning numbers already in this database into sentences, with no LLM call, exactly like the rest of this codebase's "never fabricate data" pipelines. A company synopsis ("what does this company do", "recent developments") can't honestly be a template: there's no company-description dataset in this database at all. `app/ai/company_synopsis.py` is the one place that makes a real call to the Anthropic API instead — via `app/ai/anthropic_client.py`, a thin shared `httpx` wrapper (no vendor SDK, same shape as `market_data.service`'s external calls) — grounded with the instrument's real symbol/name/sector/exchange, Redis-cached per symbol (`COMPANY_SYNOPSIS_CACHE_TTL_SECONDS`, default 24h), and returns a 502 (never canned text) if `ANTHROPIC_API_KEY` isn't set:

```bash
curl http://127.0.0.1:8000/ai/company_synopsis/AAPL -H "Authorization: Bearer <access_token>"
```

### Model Portfolio Builder

Builds a fresh, from-scratch model portfolio (not a rebalance of existing holdings — see the note below on why `optimization.optimizer` isn't reused) from a stated investor profile:

```bash
curl -X POST http://127.0.0.1:8000/model_portfolio/build -H "Authorization: Bearer <access_token>" -H "Content-Type: application/json" -d "{\"investment_amount\": 10000, \"time_horizon\": \"long\", \"risk_tolerance\": \"moderate\", \"return_expectation\": \"balanced\", \"preferred_sectors\": [\"Technology\"], \"cap_preference\": \"blue_chip\", \"dividend_preference\": \"any\"}"
curl http://127.0.0.1:8000/model_portfolio/sectors -H "Authorization: Bearer <access_token>"
```

The `app/model_portfolio/` package is deliberately split by concern, each grounded in real, already-existing app machinery:

- `screening.py` — only ever considers instruments with a real, persisted `Instrument.sector` (see the sector-classification note above) and at least `MIN_HISTORY_LENGTH` (35) days of real ingested `PriceHistory`. An unclassified or thinly-tracked symbol is silently excluded, never guessed about. If `cap_preference`/`dividend_preference` is set to anything but `"any"`, it then fetches real fundamentals (see below) for the survivors and filters again — a symbol whose fundamentals can't be fetched is excluded rather than assumed to match.
- `allocation.py` — a fresh (no current-holdings) allocation solve over the screened candidates, using the same `forward_covariance_matrix` (EWMA forward volatility × historical correlation) already used by Predictive Portfolio Risk, plus real historical mean returns. Not `optimization.optimizer.OptimizerCore`: that class always starts from an *account's existing positions* (current weights, turnover limits, rebalance plans) — a from-scratch recommendation has none of that, so this solves independently with a simpler objective chosen directly from `risk_tolerance` (`low`→min-variance, `moderate`→risk-parity, `high`→max-Sharpe), each with a per-symbol weight cap (20/30/40%) that's a documented heuristic, not a fitted value, same spirit as `optimizer.py`'s `HISTORICAL_TILT_SCALE`.
- `signals.py` — runs the same regime classifier, ML direction model, and EWMA volatility used elsewhere in this app (Stock Detail's "Run Full Analysis", Regime Detection, Volatility Forecast) fresh per candidate, since a candidate isn't necessarily anyone's held position and so has no persisted `Signal` row to read from. Also calls `compute_holding_fundamentals` (real market cap / trailing P/E / dividend yield — see below); missing fundamentals degrade to `None`/"unavailable" labels rather than a guess, same pattern as the trend signals.
- `narration.py` — the only place an LLM (via the same shared `anthropic_client.call_anthropic`) touches this feature, and only for phrasing: one batched call covering every holding, instructed to reference only the real facts it's handed (weight, momentum, volatility, regime, market-cap bucket, dividend status, and portfolio-relative valuation) and never mention sentiment or ESG/ethical claims, since no data exists for either. Matches the user's own safety rules (no buy/sell/hold language, no predictions, hedged phrasing like "Momentum weakening"/"Valuation appears stretched"). Expects back a JSON array (one object per holding); a malformed or incomplete response is a real failure (`ExternalServiceError`), not something papered over with guessed text.
- `service.py` — orchestrates the above, trims the shown portfolio to its largest ~12 positions (renormalized) for readability, computes each holding's valuation label *relative to the final portfolio's own median trailing P/E* (see below), and appends the user's exact required disclaimer text itself rather than trusting the LLM to reproduce it verbatim every time.

**Real market-cap, dividend, and valuation data — added after discovering Yahoo's direct fundamentals endpoints are now locked down.** This feature originally shipped with blue-chip/mid-cap, dividend/growth, valuation, and sentiment/ESG all explicitly unsupported, for lack of a real data source. Extending it to cover the first three required a genuine investigation, not just a code change: `fetch_market_data.py`'s existing bare-`httpx`-to-Yahoo pattern doesn't work for fundamentals — confirmed live while building this, both `query{1,2}.finance.yahoo.com/v10/finance/quoteSummary` and `.../v7/finance/quote` now return a bare 401, and the `fc.yahoo.com` cookie-priming step older scraping code relied on to get around that now 404s. `app/live_data/fetch_fundamentals.py` uses the `yfinance` package instead — a maintained OSS wrapper that absorbs exactly this kind of Yahoo API churn — to fetch real `marketCap`/`trailingPE`/`dividendYield` per symbol, Redis-cached 6h (`FUNDAMENTALS_CACHE_TTL_SECONDS`) since fundamentals move slowly but not never. `app/model_portfolio/fundamentals_classification.py` turns those into labels:
- **Cap bucket** (`classify_cap_bucket`): ≥$10B → Large-Cap/Blue-Chip, ≥$2B → Mid-Cap, else Small-Cap — a disclosed heuristic threshold, not an industry-standard definition (there isn't a single agreed one).
- **Dividend vs. growth** (`classify_dividend_growth`): a real, nonzero dividend yield → Dividend-oriented, else Growth-oriented.
- **Valuation** (`classify_valuation`): each holding's real trailing P/E judged *relative to the built portfolio's own median P/E* (≥1.3x → "elevated", ≤0.7x → "modest", else "reasonable") rather than a fixed universal number — a fixed "P/E > 25 is expensive" threshold would ignore real sector/style differences (growth tech vs. staples), so each holding is only judged against its peers in that specific portfolio. `None`/non-positive P/E → "unavailable", never a guess.

**Sentiment and ethical/ESG screening remain unsupported — also confirmed, not assumed.** While building the fundamentals integration above, `yfinance.Ticker(...).sustainability` was checked live for AAPL, ETSY, and FUBO and returned an empty result for all three — Yahoo's free ESG feed has been discontinued, not just thin for smaller names. There is also no news/sentiment API configured anywhere in this app (`MARKET_DATA_API_URL` is still the unused `https://api.example.com` placeholder). Both stay in the response's `unsupported_preferences` field rather than being faked from momentum data or a keyword heuristic. Sector-based `avoid_sectors` remains the closest real analog to an ethical-exclusion filter this system can actually enforce.

### Onboarding & Guidance Assistant

Explains StockNova's own analytics in plain English — what each module does, why it matters, how to read its numbers/charts, what high/low values imply, and its real limitations — plus free-form follow-up Q&A. Deliberately built differently from `company_synopsis`/`model_portfolio.narration`: those describe facts about the outside world or a specific computed portfolio, which genuinely need an LLM call per request. Explaining *this app's own, already-built mechanics* is a fixed, known set of facts — this app already knows its own EWMA/GARCH bands, its own risk-tolerance-to-objective mapping, its own signal-label thresholds precisely, so writing that down once in `app/onboarding/content.py` is more accurate and more reliable than asking an LLM to improvise a description of this app's own math on every request (an LLM has no way to know StockNova specifically buckets volatility at 15/30/50% unless told, and telling it means writing this content anyway).

```bash
curl http://127.0.0.1:8000/onboarding/guides -H "Authorization: Bearer <access_token>"
curl -X POST http://127.0.0.1:8000/onboarding/ask -H "Authorization: Bearer <access_token>" -H "Content-Type: application/json" -d "{\"question\": \"What does a risk-off regime mean?\"}"
```

- `content.py` — `MODULE_GUIDES`, a static list covering all eight required topics (volatility analytics, trend analytics, the portfolio optimizer, sector/theme filtering, model portfolio generation, signals/hints, risk scoring, and regime classification), each with the five required sub-fields. Every fact in it mirrors real, shipped behavior elsewhere in this codebase (e.g. the exact calm/moderate/elevated/turbulent volatility bands from `predictive.volatility_forecast`/the frontend's `VolatilitySummary`, the exact 25/10/2-point alert penalties from `alerts.service.compute_health_score`, the exact six regime labels from `predictive.regime_detection.classify_regime`) — this is reference documentation of the app's own real mechanics, not independently-sourced content that could drift from them.
- `service.py` — `GET /onboarding/guides` just returns that static content (no LLM call, no cost, always available even without an `ANTHROPIC_API_KEY`). `POST /onboarding/ask` is the one real LLM call: `answer_question()` builds a prompt that includes the *entire* static content above as grounding context, so a free-form question is answered from the same real facts, not the model's generic training-data notion of what GARCH or risk-parity means. The system prompt carries this feature's own strict safety rules (no buy/sell/hold, no predictions, no jargon unless explained, friendly tone) directly from the spec that requested this feature. The required closing disclaimer is a separate response field, appended by the router, not left to the model to remember verbatim.

### Real Alert Delivery (Email)

Every alert check in this app (`app.alerts.service`'s `check_concentration`/`check_drawdown`/`check_correlation_spike`/`check_factor_drift`) existed only as a stateless, request-driven computation — `POST /alerts` takes weights/prices/a correlation matrix directly in the request body and returns a result, with nothing proactive about it. `app/notifications/` and `app/alerts/notifier.py` turn that into a real, scheduled notification:

- `app/notifications/email_sender.py` — real SMTP delivery (`smtplib`, standard library, no third-party API or vendor account) via `SMTP_HOST`/`SMTP_PORT`/`SMTP_USERNAME`/`SMTP_PASSWORD`/`SMTP_FROM_EMAIL`/`SMTP_USE_TLS`. Empty by default; raises a clear `ExternalServiceError` rather than a silently-dropped email or a fabricated "sent" result.
- `app/alerts/notifier.py` — `evaluate_account_alerts()` computes real concentration/drawdown/correlation-spike alerts from an account's *actual current* positions and ingested price history (the same account-scoped, DB-driven pattern `intelligence.pipeline`/`performance.evaluation_pipeline` already use), not the hand-typed request body `POST /alerts` needs. Factor-drift is deliberately excluded here — it needs a stored *baseline* exposure to compare against, which nothing in this app persists yet, and inventing one would mean fabricating a comparison point.
- `app/db/models/alert_notification.py` (migration `0009`) — tracks which alert conditions have already been emailed per account, so a still-open alert isn't re-sent on every scheduled run; a resolved condition's row is deleted, so a later recurrence is correctly treated as new again rather than staying silently suppressed forever.
- `app/alerts/scheduler.py` — runs the check for every account once per `ALERT_NOTIFICATION_INTERVAL_SECONDS` (default 86400 = daily), registered in `main.py`'s `lifespan` exactly like the daily-intelligence/evaluation/weekly-report background tasks already are.
- `POST /alerts/run_now` — the same check, scoped to the caller's own accounts, for testing or an immediate check without waiting for the next scheduled run (mirrors `/intelligence/run_now`'s pattern).

```bash
curl -X POST http://127.0.0.1:8000/alerts/run_now -H "Authorization: Bearer <access_token>"
```

### Benchmark Comparison

Closes a documented, deliberate gap: `market_data.portfolio_series.build_portfolio_return_series`'s `factor_returns["market"]` (and `streaming.risk_engine`'s market proxy) is an equal-weighted average of the account's *own held symbols*, explicitly because this app has no real index feed — a reasonable stand-in for factor-model purposes, but it can't answer "how did I do vs. the S&P 500", since the equal-weighted proxy of your own holdings isn't the market. `app/performance/benchmark.py` answers that for real: `benchmark_symbol` (default `SPY`, already in `live_data.tickers.TICKER_UNIVERSE` alongside `QQQ`) is ingested and read exactly like any other instrument via the existing `live_data`/`price_history_service` pipeline — no new data source.

The portfolio's real cost-basis-weighted return series and the benchmark's real return series are aligned by actual calendar date (not just trailing count — the two aren't guaranteed to come from the same fetch), and from that: cumulative return for both, excess return, beta (`cov(portfolio, benchmark) / var(benchmark)`), and correlation — all computed the same way any statistics course would, from real numbers, not estimated or assumed. `beta`/`correlation` come back `null` (not a fabricated value) when the benchmark has no real variance over the compared period.

```bash
curl "http://127.0.0.1:8000/performance/benchmark/1?benchmark_symbol=SPY" -H "Authorization: Bearer <access_token>"
```

Example `trades.csv`:

```csv
account_id,symbol,trade_type,quantity,price,fee,trade_date
1,AAPL,BUY,10,150.0,1.0,2026-01-05T00:00:00
1,MSFT,BUY,3,300.0,0.5,2026-01-10T00:00:00
```

## 4. Test Instructions

Tests use an in-memory SQLite database (via a `get_db` dependency override in `tests/conftest.py`) and `fakeredis` for the market-data cache, so no live PostgreSQL/Redis connection is required to run them.

**Fixture design, as of Phase 4:** `conftest.py`'s `client` fixture registers a real user (`default-test-user@example.com`) via `/auth/register` and attaches the returned access token to every request that `TestClient` instance makes for the rest of the test — so any test written against `client.get(...)`/`client.post(...)` before auth existed keeps working unmodified, since the token travels with the client rather than needing to be threaded through each call. `second_client` is the same pattern under a second registered user, for multi-tenant isolation tests that need two distinct identities. `raw_client` is a plain, unauthenticated `TestClient`, for testing the auth endpoints themselves and for asserting that an unauthenticated request is rejected.

```bash
cd backend
pip install -r requirements.txt
pytest -v
```

- `tests/test_portfolio.py` — account CRUD, CSV ingestion (including partial-failure rows), oversell rejection.
- `tests/test_portfolio_position_recompute.py` — `avg_cost` is the weighted average of BUYs only (a SELL reduces `quantity` without touching it); rebuying after fully selling out resets `avg_cost` to the new lot's price rather than carrying the old one forward at a now-meaningless weight; and — the actual point of the refactor — entering the same three trades out of chronological order (a later BUY recorded before an earlier one, then a SELL) produces the *same* `avg_cost` a properly-ordered entry would, because the ledger is replayed by `trade_date`, not by insertion order.
- `tests/test_portfolio_holdings.py` — `build_portfolio_market_summary()` directly: no positions produces an all-zero summary; a symbol with no ingested price history gets `has_price_data=False` and falls back to `current_value == invested_value` rather than breaking or fabricating a price; a symbol with real seeded `PriceHistory` produces exact expected invested/current value, unrealized P&L (+%), and day change (+%) from known prices; a mix of priced/unpriced positions aggregates correctly (the unpriced one contributes to invested/current value but not day P&L); the router endpoint (`GET /portfolio/positions/summary`) rejects another user's `account_id` with 404 and requires auth.
- `tests/test_market_data.py` — cache-aside behavior (external call happens once, second call is served from cache) for price and FX lookups.
- `tests/test_analytics.py` — volatility, drawdown, and correlation numerical correctness plus validation-error paths.
- `tests/test_factors.py` — regression recovers known betas from synthetic data, portfolio exposure weighting, factor correlation shape.
- `tests/test_attribution.py` — position returns, weighted contributions sum to the portfolio return, sector/factor aggregation.
- `tests/test_optimization.py` — weights sum to 1 and respect max-weight/sector-cap constraints for all three objectives (min-variance, max-Sharpe, risk-parity).
- `tests/test_alerts.py` — each alert type's trigger condition and the 0–100 health score's bounds.
- `tests/test_ai_daily_briefing.py` — the rule-based briefing reports volatility change, factor drift, top contributor, and active alerts when present.
- `tests/test_phase2_endpoints.py` — one integration test per new endpoint (`/analytics/factors`, `/attribution`, `/optimize`, `/health`, `/alerts`, `/ai/daily_briefing`, price history ingest/fetch) through the full FastAPI router layer.

- `tests/test_connection_manager.py` — the `ConnectionManager` dispatcher: registers/accepts, broadcasts only to the right channel, drops a subscriber whose `send_text` raises, using a fake in-process WebSocket (no real network needed).
- `tests/test_streaming_risk_engine.py` — `RiskEngine.evaluate()` flags high volatility, drawdown, and correlation spikes from constructed rolling-window data, sets a beta baseline on first call, and caps `event_log` at 100 entries.
- `tests/test_ai_live_monitor.py` — `AIMonitor.react_to_events()` produces the right headline severity, tracks `latest()`/`recent()` history.
- `tests/test_broker_sync.py` — `AlpacaClient` against mocked `httpx` responses (success, 429 rate-limit, 401 unauthorized), and `sync_positions`/`sync_trades` correctly upserting `Position`/`Trade` rows through the full `/broker/*` router.
- `tests/test_streaming_endpoints.py` — each WebSocket route accepts a connection and sends its initial snapshot message (via `TestClient.websocket_connect`), plus `GET /ai/live_monitor` with no events yet.
- `tests/test_market_stream.py` — `is_us_equity_market_open()` against fixed Eastern-time instants (during regular hours, before open, after close, on a weekend), `tick()` stamping every tick with the right `exchange` (including the `DEFAULT_EXCHANGE` fallback for an unrecognized symbol) and a boolean `market_open`, and — using a `_RecordingRng` stand-in for `random.Random` so the exact `(mu, sigma)` passed to `gauss()` can be asserted on directly rather than inferred from noisy output — that `tick()` requests `EXTENDED_SESSION_VOLATILITY` when the market is closed and `REGULAR_SESSION_VOLATILITY` when it's open. Its tests monkeypatch the module's shared `ai_monitor` singleton to a fresh instance for the duration of each test — `tick()` calls `ai_monitor.react_to_events()` even when there are no risk events, and without this isolation that call would leak "commentary already seen" state into `test_streaming_endpoints.test_live_monitor_endpoint_with_no_events`, which assumes a pristine `ai_monitor` (a real cross-test pollution bug caught while adding this file, not a hypothetical one — alphabetical test collection runs this file before that one).

I additionally verified `/ws/market` against the actual running `uvicorn` process (not just `TestClient`) with a real `websockets` client and confirmed it returns a live snapshot — see the Phase 3 curl/WS section above for that exact script.

- `tests/test_predictive_volatility.py` — EWMA/rolling volatility shape, spike detection, GARCH parameter recovery and stationarity, GARCH forecast converging toward the long-run variance, EGARCH producing valid positive forecasts.
- `tests/test_predictive_regime.py` — the Kalman filter measurably smooths noisy prices, `classify_regime` always returns one of the six valid labels, a constructed high-volatility crash is correctly labeled `liquidity-crisis`/`rate-shock`/`risk-off`, the Markov-switching transition matrix rows sum to 1.
- `tests/test_predictive_factors.py` — rolling beta recovers an exact known coefficient (1.5) from a noiseless synthetic relationship, drift detection on a linearly-trending beta series recovers the exact slope and flags the warning, PCA explained-variance ratios sum to 1 with the full component set.
- `tests/test_predictive_stress.py` — rolling correlation of a series with itself is exactly 1, correlation-spike forecasting on a trending series correctly predicts a spike, stress propagation recovers an exact known sensitivity (2.0x) from a noiseless linear relationship.
- `tests/test_predictive_ml_signals.py` — both model types produce valid probabilities that sum to 1, feature importances cover all five engineered features, `IsolationForest` flags an injected 50% single-period price jump as an anomaly.
- `tests/test_predictive_portfolio_risk.py` — the forward covariance matrix's diagonal matches each asset's own forward variance, Monte Carlo expected drawdown is non-positive and the 95th-percentile worst case is at or beyond the mean.
- `tests/test_predictive_insights.py` — every one of the six regime labels produces its own distinct action text, and each of the other signal types (volatility spike, beta drift, correlation spike, direction probability, expected drawdown, concentration) independently produces its expected insight.
- `tests/test_predictive_endpoints.py` — one integration test per `/predict/*` endpoint plus `/ai/predictive_insights`, through the full FastAPI router layer with realistic synthetic payloads, plus `GET /predict/portfolio_data/{account_id}`: empty for a no-positions account, real aligned returns/weights/factor/dates for an account holding symbols with real ingested history, 404 for another user's account, 401 unauthenticated.
- `tests/test_portfolio_series.py` — `build_portfolio_return_series()` directly: empty positions produce an empty series rather than erroring; a held symbol with no (or too little) ingested `PriceHistory` is reported in `skipped_symbols`, not silently dropped or blocking the rest; multiple held symbols get aligned to the same trailing length with a correctly-shaped equal-weighted "market" factor; weights reflect real `quantity * avg_cost`; `dates_by_symbol` are real, strictly-increasing ISO calendar dates aligned 1:1 with `prices_by_symbol`, not fabricated placeholders.

**Two real bugs this test suite caught and fixed, worth knowing about:** (1) a `ddof` mismatch between `np.cov` (which defaults to `ddof=1`) and `np.var` (which defaults to `ddof=0`) silently biased every beta/sensitivity calculation by a factor of `n/(n-1)` — small for large windows, but a real, systematic bias. Found via a unit test with an exact expected coefficient (1.5) that came back as 1.58. Fixed in `factor_forecast.rolling_betas`, `stress_propagation.stress_propagation`, **and** the Phase 3 `streaming.risk_engine.compute_betas`, which had the identical bug (its own tests hadn't caught it since they only checked shape, not exact values). (2) The initial GARCH optimizer used a hard SLSQP inequality constraint for the stationarity condition, which failed to converge on some return series; switched to a soft-penalty term inside the likelihood optimized via L-BFGS-B, which is markedly more robust in practice for GARCH MLE.

- `tests/test_intelligence_repository.py` — `SignalRepository.upsert()` creates then updates the same `(portfolio_id, asset, date)` row rather than duplicating it, `get_latest()` returns only the most recent date's rows, `get_history()` respects the `asset` filter and `limit`.
- `tests/test_intelligence_pipeline.py` — `DailyIntelligencePipeline.run()` returns `[]` gracefully both when there's no ingested price history at all and when an account holds no positions; with real price history seeded (via the `seeded_price_history` fixture — ~60 days of realistic random-walk `PriceHistory` rows for a fixed symbol set, the post-Phase-0 replacement for the old mock-stream-mutating fixture) and positions bought in those symbols, it produces one fully-populated `Signal` per *held* symbol with a valid regime label — and only for symbols actually held, not the full seeded set, when an account holds just one of them; running twice for the same date upserts rather than duplicates; real position weights are used.
- `tests/test_intelligence_summary.py` — the daily summary aggregates the dominant regime and average forward volatility/drawdown/probability-up correctly, flags factor drift only above the 1.5 threshold, and deduplicates repeated recommendations across assets while preserving distinct ones.
- `tests/test_intelligence_endpoints.py` — `POST /intelligence/run_now`, `GET /intelligence/today`, `GET /intelligence/history` (including the `asset` filter), `GET /ai/daily_intelligence` (with and without existing signals), and `/ws/intelligence`'s initial snapshot — all through the full FastAPI router layer.

**A real bug this specific test suite caught:** the `/ws/intelligence` route was initially declared on the same prefixed `APIRouter` as the REST endpoints, which silently mounted it at `/intelligence/ws/intelligence` instead of `/ws/intelligence` — `client.websocket_connect("/ws/intelligence")` failed with an immediate `WebSocketDisconnect`, which is what caught it. See the "Important gotcha" note in the Integration Instructions above.

- `tests/test_auth.py` — password hashing round-trips, register (success, duplicate-email rejection, weak-password rejection for several invalid passwords), login (success, wrong password, unknown email), refresh (success, rejecting a token of the wrong type), JWT encode/decode round-trip plus expired-token and tampered-token rejection, a protected endpoint rejecting a missing/malformed token and accepting a valid one, and `/auth/me` returning the caller's profile (or 401 when unauthenticated).
- `tests/test_multi_tenant_isolation.py` — using both `client` and `second_client`: two users can each name an account the same thing (uniqueness is per-user, not global), a user's account list never includes another user's accounts, a user gets 404 (not 403) reading/updating/deleting another user's account or posting a trade against it, CSV ingestion rejects individual rows that reference another user's `account_id` without failing the whole upload, positions/trades listings are scoped per user, and the intelligence/AI/broker endpoints all reject a cross-user `portfolio_id`/`account_id` the same way.
- `tests/test_broker_credential_encryption.py` — Fernet encrypt/decrypt round-trips correctly, the same plaintext produces different ciphertext on each call (confirming Fernet's nonce, not a deterministic cipher), `POST /broker/connect` stores the encrypted values in the `broker_credentials` table (checked directly via a `db_session` query — the plaintext credentials never touch a row), connecting twice for the same `(user_id, account_id, broker)` updates the existing row instead of duplicating it, and `sync_positions` decrypts the stored credentials correctly before using them (verified against a mocked `httpx.get`).

**Two real bugs this specific test suite caught:** (1) several pre-existing unit-level tests called functions whose signatures had changed under the multi-tenancy retrofit (`SignalRepository.upsert`/`get_latest`/`get_history` now require `user_id`; the old in-memory broker-credential lookup function was removed) — caught immediately as `TypeError`s on the first post-retrofit test run, fixed by updating each call site to pass the now-required `user_id` (or, for the broker case, to query `BrokerCredentialRepository` instead of the removed function). (2) a genuinely self-inflicted bug in a new test itself: `test_jwt_rejects_expired_token` monkeypatched `jwt_service._create_token` with a replacement that called `jwt_service._create_token(...)` internally — after patching, that name pointed at the replacement itself, causing infinite recursion. Fixed by capturing the original function into a local variable before calling `monkeypatch.setattr`.

- `tests/test_performance_pipeline.py` — `EvaluationPipeline.run()` computes correct 1d/3d/7d horizon returns and hit rate against real ingested `PriceHistory` data, stores rolling metrics for every asset it touches, gracefully skips a signal with no price history at all, never evaluates a signal dated on the evaluation date itself, never re-evaluates an already-evaluated signal (no duplicate `signal_performance` row), and correctly scopes to the requested `user_id`.
- `tests/test_performance_metrics.py` — each rolling metric in isolation against hand-constructed rows: `hit_rate_1d` (ML-based), `directional_accuracy` (trend-based, genuinely independent of `hit_rate_1d`), MAE/RMSE, the relative `volatility_forecast_error`, `regime_prediction_accuracy`, the `factor_drift_error`/`correlation_spike_accuracy` proxies, ML precision/recall, and that `alpha_score` is exactly the product of its three documented components. Also covers `compute_and_store_metrics` persisting (and updating in place on a second call) a `SignalMetrics` row with a `volatility_model_errors` breakdown.
- `tests/test_alpha_engine.py` — a signal that's right every time scores Tier 1 with a positive `alpha_1d/3d/7d`; a signal that's wrong every time scores exactly 0 (hit_rate=0 zeroes the product regardless of the Sharpe term's sign) and lands in Tier 3; `alpha_trend` is positive when the second half of the lookback window clearly outperforms the first; `rank_signals` orders assets by `alpha_1d` descending and stays scoped to one portfolio.
- `tests/test_ai_alpha_analyst.py` — the empty-data placeholder narrative, correct strongest/weakest signal identification (Tier 1 vs Tier 3), regime-performance aggregation, and the ML precision/recall summary sentence appearing once there's ML data to summarize.
- `tests/test_performance_endpoints.py` — every `/performance/*` endpoint plus `/ai/alpha_analyst` through the full FastAPI router layer (including the empty-state responses), `/ws/performance`'s snapshot message and its missing-token rejection, cross-user 404s on every portfolio-scoped endpoint, `run_now` only ever evaluating the calling user's own signals, and the unauthenticated-request 401.

- `tests/test_report_builder.py` — `week_bounds()` on a Sunday reference (its own week end) and a Monday reference (the previous Sunday); a fresh account with no positions/signals produces a graceful all-`None`/empty report rather than crashing; total return and top/bottom contributors come out correct against real ingested `PriceHistory` and positions; volatility change and dominant regime are computed correctly from a week's `Signal` rows vs. the previous week's; stress and correlation-spike events are counted correctly from `Signal.stress_impact`/`correlation_spike_prob`; signal-performance figures are correctly scoped to just that week's `SignalPerformance` rows.
- `tests/test_report_scheduler.py` — `seconds_until_next_run()` from a Monday morning, from just after Sunday 23:00 UTC (rolls to the *following* Sunday), and from exactly Sunday 23:00 UTC (rolls a full 7 days, doesn't fire twice); `run_weekly_reports_once()` generates exactly one report per account across two different users and persists both `report_json` and a valid PDF blob. These two tests monkeypatch `reports.scheduler.SessionLocal` to the test's in-memory SQLite session factory — `run_weekly_reports_once` opens its own session (it also runs from a background asyncio task with no request to inject one via `Depends`), so without that monkeypatch it would silently talk to whatever real database `DATABASE_URL` resolves to instead of the test's data.
- `tests/test_weekly_report_storage.py` — `WeeklyReportRepository.upsert()` creates then updates the same (user, portfolio, week) row rather than duplicating it (including updating `pdf_blob`), `get_latest()` returns the most recent week, `get_history()` respects `limit`, and `to_read()`'s `has_pdf` flag reflects whether `pdf_blob` is set.
- `tests/test_ai_weekly_analyst.py` — the empty-report placeholder narrative; gain/loss framing; the "volatility climbing" and "review weakest contributor" and "hit rate below 40%" recommended-action triggers; stress-event risk commentary; and regime-transition/Tier-1-asset mentions in the narrative and top-3 list.
- `tests/test_pdf_builder.py` — an empty report still produces valid, non-trivial PDF bytes (`%PDF` header) without crashing (this is what caught the `multi_cell` cursor-position bug described above), and a fully-populated report produces a larger PDF than the empty one.
- `tests/test_reports_endpoints.py` — every `/reports/*` endpoint plus `/ai/weekly_report` through the full FastAPI router layer (including empty-state responses), the PDF endpoint's content-type/attachment header and its 404 when no report exists yet, `/ws/reports`'s snapshot message and missing-token rejection, cross-user 404s on every portfolio-scoped endpoint (including the PDF endpoint), `run_now` only ever generating reports for the calling user's own accounts, and the unauthenticated-request 401.

- `tests/test_optimizer_core.py` — no positions and no price history both produce a graceful empty result with explanatory notes rather than crashing; a single held asset gets `1 - cash_buffer` weight trivially; `mean_variance` weights sum to 1 and respect `max_weight`; `risk_parity` gives materially more weight to the lower-volatility of two assets; `cash_buffer` reduces total invested weight by exactly that amount; `turnover_limit` keeps the solution within the allowed distance of current holdings (verified via a real SLSQP-infeasible-from-uniform-start case, which is what led to starting `x0` from current weights instead — see the design notes above); `sector_caps` bind correctly across two distinctly-sectored holdings; `factor_aware` reports its net-beta adjustment; `regime_aware` reports the regime and its risk-aversion multiplier; `ml_enhanced` allocates more to the asset with the stronger bullish ML signal even when both assets have identical historical return profiles (isolating the signal's effect from any historical confound).
- `tests/test_rebalancing_engine.py` — no trades when weights are unchanged; a full reallocation produces one BUY and one SELL trade with turnover of exactly 1.0 (not 2.0 — the halving convention); estimated cost scales correctly with turnover and the `cost_bps` assumption; a partial rebalance only lists the assets that actually changed; a brand-new position and a full exit both produce a trade.
- `tests/test_optimization_storage.py` — `OptimizationRepository.upsert()` creates then updates the same (user, portfolio, date) row; `get_latest()`/`get_history()` behave like their Phase 5/6 counterparts; `to_read()` correctly reconstructs the full `OptimizationResultRead` (current weights, factor exposures, alpha scores, regime context, rebalance plan) purely from the `rationale`/`risk_metrics` JSON columns.
- `tests/test_ai_allocation_analyst.py` — the empty-result placeholder; rationale/risk/factor/regime commentary text against a fully-populated result; top-adjustments ranked by the magnitude of the weight change; the "no material rebalancing trades" and "no factor/regime data" fallback messages.
- `tests/test_optimization_endpoints.py` — every `/optimization/*` endpoint plus `/ai/allocation_analyst` through the full FastAPI router layer (including empty-state responses), invalid-method rejection (422), running twice the same day updating rather than duplicating, cross-user 404s on every portfolio-scoped endpoint including `POST /optimization/run` itself, one user's run never touching another user's stored result, and the unauthenticated-request 401.

**A real naming collision this phase's own verification caught:** the Phase 7 spec's `api/optimization.ts`, `useOptimization()` hook, `OptimizationPage`, and an `OptimizationConstraintsInput` type all collided with names Phase 2's stateless `/analytics/optimize` page already used. Resolved by keeping Phase 2's files exactly as they were and giving Phase 7's new, DB-backed engine distinctly-named counterparts throughout — `api/portfolioOptimization.ts`, `usePortfolioOptimization()`, `PortfolioOptimizationPage` at `/portfolio-optimization`, and a `PortfolioOptimizationConstraints` type — rather than one silently overwriting the other. See the frontend README for the full list of renamed files.

- `tests/test_live_data_fetch.py` — `fetch_ohlcv` against a mocked Yahoo-shaped response: OHLCV normalization and the `gmtoffset` date shift, a `null`-close session skipped without disturbing neighboring rows, weekend rows filtered for a normal equity, weekend rows *kept* for a `-USD` symbol, `ExternalServiceError` raised on a Yahoo-reported error/empty result/network failure; `fetch_all` continuing past one symbol's failure.
- `tests/test_live_data_ingest_helpers.py` — `build_ingest_csv` emits only `symbol,date,close` (no OHLCV fields leak through); `compute_missing_days` uses business-day continuity for equities and calendar-day continuity for `-USD` symbols (verified with real, checked weekday dates, not assumed ones); the fewer-than-two-dates and no-gaps edge cases.
- `tests/test_live_data_ingest_runner.py` — `run_ingestion_for_symbol` posts the correct narrowed CSV and returns a correct summary; the no-rows-fetched case never calls the ingest endpoint at all; a transient failure is retried and can still succeed; exhausting all retries returns a graceful zero-result summary rather than raising; a fetch-side `ExternalServiceError` is handled the same way. Uses a `FakeSession` test double rather than mocking `httpx` directly, since `ingest_runner.py` only depends on `AuthenticatedSession`'s two public methods.
- `tests/test_live_data_validation.py` — `validate_price_rows` flags negative/zero/missing close prices and missing dates, reports (but doesn't fail on) a real business-day gap, and treats "no rows at all" as valid-but-empty rather than an error; `fetch_and_validate_via_api` correctly parses `PriceHistorySeries`'s actual response shape (`points[].price_date`/`close_price`).
- `tests/test_live_data_router.py` — `GET /live_data/status` returns all 7 universe tickers even with zero ingested rows; `POST /live_data/run_ingestion` (with `fetch_ohlcv` monkeypatched — never a real network call in the automated suite) actually persists through the real `price_history_service.ingest_price_history_csv`, verified by a follow-up `status` call; an empty request body defaults to the full universe; a fetch failure on one symbol doesn't block another's ingestion; both endpoints reject unauthenticated requests; and the "isolation" test specific to this phase — two different authenticated users see identical shared status for the same ingested symbol, since `PriceHistory` is global data, not per-tenant (see the design notes above for why this differs from every other phase's isolation test).

**Two real test-authoring bugs this phase's own verification caught (both in the tests, not the application code):** a null-close normalization test picked arbitrary Unix timestamps without checking they landed on weekdays under the mocked `gmtoffset`, so the intended "one row dropped for a null close" assertion was confounded by an incidental weekend-row filter also firing — fixed by computing and verifying the exact weekdays first. A "fetch fails for AAPL, succeeds for MSFT" router test reused a fixture list whose rows all hardcoded `"symbol": "AAPL"` internally, so the "MSFT succeeds" branch actually ingested its rows as AAPL data (`build_ingest_csv`/the real ingest endpoint key off each row's own `symbol` field, not the outer loop variable) — fixed by re-tagging the fixture rows with the correct symbol before reusing them.

- `tests/test_backtest_storage.py` — `BacktestRepository.upsert()` creates then updates the same `(symbol, model_type)` row; different `model_type`s for the same symbol are kept as separate rows; `get_all()`/`get_for_symbol()` behave as expected; an empty (no-sample) result persists correctly with `date_range_start=None` rather than crashing on a missing date range.
- `tests/test_backtest_router.py` — `GET /backtesting/results` starts empty; `POST /backtesting/run` (with `backtest_ml_direction_signal` monkeypatched — no real network/model-training cost in the automated suite) persists and returns results, is rejected above 5 symbols or with an empty list (`422`), handles a gracefully-skipped symbol, updates rather than duplicates on a second run, is shared identically across two different authenticated users (global data, not per-tenant — same pattern as `/live_data`), and rejects unauthenticated requests.
- `tests/test_walk_forward.py` — the load-bearing test is `test_backtest_never_trains_on_the_day_it_is_predicting`, which monkeypatches `ml_signals.train_and_predict_direction` to capture every training window and asserts the price for the day being predicted is never in it — this is what actually proves there's no lookahead bias, not just an assumption. Also covers: insufficient-history and model-non-convergence both skip gracefully rather than crashing; `_summarize`'s hit-rate/precision/recall/baseline math against hand-computed expected values (including a caught arithmetic mistake in the test itself — see below); and one true end-to-end run against real, freshly-ingested `PriceHistory` asserting the result is well-formed (not a specific accuracy number, which would be asserting a property of a random dataset rather than of the code).
- `tests/test_config.py` — `Settings` accepts the checked-in dev-default secrets when `ENV` isn't `production`; rejects each of `JWT_SECRET_KEY`/`BROKER_ENCRYPTION_KEY` individually when `ENV=production` and that secret is still the default; accepts `ENV=production` with real rotated values; the `ENV` check is case-insensitive (`"Production"` also triggers it).

**A real arithmetic mistake in a test, caught immediately by running it:** `test_summarize_computes_hit_rate_and_baselines_correctly`'s hand-computed expected "always-up baseline" was miscounted (claimed 3 of 4 sample days were "actually up" when only 2 were) — the test failed on first run with a clear, correct actual-vs-expected diff, which is exactly what caught it; fixed by recounting.

- `tests/test_email_sender.py` — `send_email` raises `ExternalServiceError` when unconfigured before any network call is attempted; a real SMTP send starts TLS and logs in with the configured credentials (verified against a fake SMTP client, never a real network call in the automated suite); login is skipped when no username is configured; an underlying `smtplib` failure is wrapped, not swallowed.
- `tests/test_alerts_notifier.py` — `evaluate_account_alerts` against real seeded positions and price history: no positions produces no alerts; a fully concentrated single position triggers a concentration alert; a real, seeded price crash triggers a drawdown alert; two symbols given identical real price movement (so their correlation is exactly 1.0) trigger a correlation-spike alert. `evaluate_and_notify_account`: a new alert is emailed and recorded; an already-open alert is not re-sent on a second run; a full resolve-then-recur cycle (four equal 25% positions → concentrate into one → still-open isn't repeated → rebalance back to resolve it, deleting its record → re-concentrate, which correctly re-notifies as new) proves the diffing logic end to end; a failed/unconfigured email still reports the alert rather than losing it. The router's `/alerts/run_now` returns the new alerts and requires auth.
- `tests/test_benchmark.py` — raises when no held symbol has enough history, and separately when the benchmark symbol was never ingested at all; a portfolio whose return is deliberately set to an exact multiple of a real, varying benchmark return series recovers that exact beta (2.0) and a correlation of exactly 1.0 — not just "some plausible number" but the precise, hand-derivable value for a linearly-scaled relationship, the same rigor as this codebase's other exact-coefficient-recovery tests (`rolling_betas`, `stress_propagation`). The router enforces account ownership (404 for another user's account) and requires auth.

**Note on `scipy`:** the pinned `scipy==1.16.3` was chosen deliberately over the newest release (1.18.x) — on this dev machine, 1.18.x's bundled `_cyutility` native module was blocked by a Windows Application Control policy at import time, while 1.16.3 imports cleanly. If your environment has a similar policy, prefer `scipy>=1.15,<1.17` for the optimizer.

- `tests/test_anthropic_client.py` — the shared `call_anthropic` helper: missing-API-key raises before any request is made, multiple text content blocks are concatenated, the exact request shape (URL, headers, model/system/messages/max_tokens) sent to the API, an `httpx` transport error and an empty completion both raise `ExternalServiceError`.
- `tests/test_ai_company_synopsis.py` — unknown symbol raises `NotFoundError`; a successful generation is cached (the mocked `call_anthropic` is invoked exactly once across two calls for the same symbol, case-insensitively); an upstream failure propagates as `ExternalServiceError`; the router returns 200 with the generated synopsis, 404 for an unknown symbol, and 502 when no API key is configured.
- `tests/test_sector_classification.py` — `backfill_sector_classification` classifies only symbols in the known list and leaves others `None`; never overwrites an already-set sector (even a non-default one); is idempotent (a second run reports zero updates).
- `tests/test_model_portfolio.py` — the full `app/model_portfolio` package: screening respects preferred/avoid sectors and excludes unclassified/thin-history symbols (falling back to the full universe with an explanatory note when a preferred sector matches nothing); screening also filters by real cap/dividend preference (mocked fundamentals), excludes a symbol whose fundamentals can't be fetched when such a preference is set, and confirms fundamentals are never even fetched when both preferences are `"any"`; allocation weights always sum to 1 and the automatic bound-widening fallback kicks in when a risk tier's weight cap is infeasible for a small candidate set; per-holding trend signals return real values with enough history and degrade to explicit "unavailable" labels (never a guess) with too little, and `compute_holding_fundamentals` does the same for a fundamentals-fetch failure; narration parsing handles a clean JSON array, a markdown-code-fenced one, and raises `ExternalServiceError` on invalid JSON or a response missing an expected symbol; a full end-to-end build (with only `narration.generate_holding_narratives` mocked, a default fundamentals mock applied everywhere else) produces holdings whose weights and dollar allocations sum correctly, includes the exact required disclaimer and the (now much shorter) unsupported-preferences disclosure, and 401s when unauthenticated; a dedicated test with three symbols at deliberately different P/E ratios confirms `classify_valuation`'s portfolio-relative math end to end (cheapest → "modest", median → "reasonable", priciest → "elevated"); and a router test confirms `cap_preference`/`dividend_preference` reach the response's `cap_bucket`/`dividend_label` fields.
- `tests/test_fetch_fundamentals.py` — `get_fundamentals` (with `yfinance.Ticker` mocked, never a real network call in the automated suite): extracts and caches `marketCap`/`trailingPE`/`dividendYield` (second call for the same symbol doesn't re-call the mock), handles a response missing all three fields by returning `None`s rather than crashing, and wraps any underlying exception in `ExternalServiceError`.
- `tests/test_fundamentals_classification.py` — every classification/matching function in isolation: cap-bucket thresholds at both boundaries plus the `None`-input case; dividend-vs-growth on a zero, positive, and `None` yield; valuation's three bands computed as an exact ratio against a peer median (1.5x/1.0x/0.5x) plus every "unavailable" input combination (missing P/E, missing peer median, non-positive P/E); and the cap/dividend preference-matching helpers' "any", matching, non-matching, and unknown-value (`None`) cases.
- `tests/test_onboarding.py` — `MODULE_GUIDES` covers exactly the eight required topics with every required field non-empty; the exact required disclaimer wording; `answer_question` (with `call_anthropic` mocked) sends a prompt that actually contains the real static content (not just a generic mention — asserts specific real facts like "EWMA" and "risk-parity" appear) and the safety rules in the system prompt; and the router's `/onboarding/guides`/`/onboarding/ask` endpoints for success, 401 unauthenticated, 422 on an empty question, and 502 propagated from an upstream LLM failure.
- `tests/test_entitlements.py` — `app.entitlements.resolve()` directly: active Mini vs. Enterprise editions and their `labs` feature flag; `past_due` still grants access with `grace=True`; a canceled subscription and a missing subscription both deny access and force the response down to Mini-with-no-features; a `suspended` org denies access even with an active subscription underneath; `edition_override` wins over the plan's own edition; `feature_overrides` merge on top of (not replace) the plan's feature set; the resolved `role` comes from the caller's `Membership` row.
- `tests/test_multitenancy.py` — end-to-end through the real routers: registering defaults to a trialing Mini org with the caller as `owner`; registering with `plan_code=enterprise` grants `labs`; `plan_code=internal` is rejected by request validation (`internal` isn't a registrable literal); login returns `org`+`entitlements`, and returns 402 with an `entitlements` payload when the org's subscription doesn't grant access; `/auth/me` includes `org`/`entitlements`/`is_platform_admin`; a tenant's own access token gets a 403 from `/platform/orgs`; a seeded platform admin can list orgs and `PATCH` a subscription, which bumps `entitlements_ver`; bumping `entitlements_ver` out from under a live token makes the next `/auth/me` call return 409 `entitlements_stale`; inviting past the plan's seat limit returns 402; inviting an existing user adds them to `/org/members`; `/billing/plans` only ever returns the two public plans, never `internal`; `bootstrap_superadmin` promotes an existing user in place rather than duplicating them.

## 5. Editions and Billing

StockNova ships two editions on top of one shared codebase:

- **Mini** — the default, ~10-item nav (Dashboard, Holdings, Guide, Performance, Risk, Alerts & Health, Optimization, Data Validation, Weekly Report, Broker Sync).
- **Enterprise** — everything Mini has, plus every older/experimental page as a collapsible **Lab** section in the sidebar (Analytics, Scenario Simulator, AI Console, Factor Model, the `/predict/*` pages, Model Portfolio Builder, Benchmark Comparison, and more). Nothing was deleted to build this — every route in `frontend/src/router.tsx` still exists; `frontend/src/config/nav.ts`'s `LAB_NAV` + `guardRoute()` just gate them behind the `labs` feature flag, and each renders behind a "Lab module — not part of the official book" banner (see `AppLayout.tsx`).

**Billing is per-organization, never per-user.** A `User` can belong to multiple `Organization`s via `Membership` (role: owner/admin/pm/viewer); an `Organization` has at most one *open* `Subscription` at a time (enforced by a partial unique index — see `app/db/models/subscription.py`) to a `Plan` (`mini` / `enterprise` / `internal`, seeded by migration `0010`). `app/entitlements.py`'s `resolve()` is the single source of truth for what an org's subscription actually grants — access, edition, and the per-feature flags — and every access decision (routers, `/auth/me`, the frontend's `guardRoute`) traces back to it rather than re-deriving its own logic.

**Superadmin bootstrap:** set `STOCKNOVA_SUPERADMIN_EMAIL` (and optionally `STOCKNOVA_SUPERADMIN_PASSWORD`) and restart the app. `app/auth/bootstrap.py` runs once at startup: if the account doesn't exist yet, it's created (a password is generated and printed to stdout *once* if you didn't set one — never logged to a file, never a default you can guess); if it already exists, it's promoted to `platform_role=superadmin` in place. Sign in at `/login` with that email — a platform admin with no organization is routed straight to `/platform`.

**Promoting an org from Mini to Enterprise:** as a superadmin, open `/platform`, search for the org, and either change its subscription's `plan_code` to `enterprise` or set `edition_override` directly (the override always wins and is meant for comping/pinning an account without a fake plan row) via `PATCH /platform/orgs/{id}/subscription`. This bumps `entitlements_ver`, which is what makes a *live* session pick up the change: the next `/auth/me` call (or the next access-token refresh) compares the token's own `ent_ver` claim against the org's current one and returns 409 `entitlements_stale` on a mismatch, so the frontend knows to re-fetch rather than act on stale access — nothing about entitlements is ever trusted from the JWT alone.

**Reviving a Lab route for a Mini account without a plan change:** set that org's `feature_overrides` to `{"labs": true}` via the same `PATCH /platform/orgs/{id}/subscription` endpoint (`edition_override` field is separate from `feature_overrides` — the latter merges on top of the plan's own features in `resolve()`). The route was never removed from the router; this only flips the flag that `guardRoute()` checks.

**What Phase A shipped:** the plans/organizations/memberships/subscriptions/billing_events/audit_log schema and backfill migrations (`0010`, `0011`); the `resolve()` entitlements engine; backward-compatible `/auth/register` (`org_name`/`plan_code` are optional, defaulting to a personal Mini workspace — the pre-existing email+password contract still works unchanged) and `/auth/login` (402 with an entitlements payload when access is denied), `/auth/me` (now returns `org`+`entitlements`, 409 on a stale token), and `/auth/switch-org`; tenant `GET/PATCH /org*` endpoints (member list, seat-checked invites, role changes); the `/platform/*` superadmin console (org search/provision/patch-subscription, user search/disable, audit log) and its React admin page at `/platform`; the sidebar's Mini/Lab split, the Lab banner, the Mini→Lab route guard (`/upgrade`), the billing-locked full-screen state for a session whose org loses access mid-token-lifetime, and the Mini/Enterprise/Trial/Past-due chip in the header.

**Explicitly not done in Phase A (follow-ups):**
- **Stripe.** No webhook, no checkout — `app/billing/router.py` only exposes the public plan list. Manual/superadmin-provisioned subscriptions (`source="manual"` / `"internal"`) fully cover the app's own needs today.
- **Invite-by-email.** `POST /org/invites` requires the invitee to already have a StockNova account (looked up by email) — there's no invite token or email sent yet. Inviting someone who hasn't registered returns a 404 telling the inviter so.
- **Impersonation.** The `impersonation_tickets` table and `POST /platform/orgs/{id}/impersonate` from the original spec were deferred entirely — not started.
- **Refresh-token rotation / sliding sessions, and re-parenting `Account`/`Position` with an `org_id`** — portfolio data stays user-owned for now, per the original scoping's own allowance; multi-book rollup across an org's members is not yet implemented even though the `multi_book_rollup` feature flag exists.
- **Frontend org-membership UI.** The backend member-list/invite/role-change endpoints are built and tested; there's no settings page wired up to call them yet.
- The Alembic migrations (`0010`, `0011`) were written and reviewed carefully against the existing migration style, but have **not been run against a live PostgreSQL database** in this environment (no local Postgres/Docker available) — run `alembic upgrade head` against a disposable database before deploying, and don't push this to a production database without that check.

## 6. Database backups

Both independent market databases (US production and the India stack) are backed up daily by `.github/workflows/backup.yml`, which runs on the VPS's self-hosted runner at **03:30 UTC** and can be started by hand from **Actions -> Database backup -> Run workflow**.

- **What:** `pg_dump --format=custom` (compressed), taken through `docker compose exec`, so no database port is published. The archive is checked with `pg_restore --list`, encrypted with OpenSSL AES-256-CBC using PBKDF2 (600,000 iterations), authenticated with HMAC-SHA256 using a separately derived integrity key, decrypted to a temporary file, and checked again before the encrypted file is retained. The `.hmac` sidecar is required.
- **Where:** `~/stocknova-backups/stocknova-us-<UTC timestamp>.dump.enc` and `stocknova-in-<UTC timestamp>.dump.enc` on the VPS, each with a required `.hmac` sidecar, kept **14 days** with owner-only permissions, outside the git checkout. **Do not upload database dumps as GitHub Actions artifacts** while this repository is public.
- **Required secret:** configure the GitHub Actions repository secret `BACKUP_ENCRYPTION_KEY` with a randomly generated passphrase of at least 32 characters. It must be independent from `BROKER_ENCRYPTION_KEY`. Store it in the organisation password manager as well. The workflow intentionally fails rather than writing an unencrypted backup if this secret is missing.
- **Sensitive data:** the database contains user emails, password hashes and broker credentials encrypted with `BROKER_ENCRYPTION_KEY`. A restore needs both the backup passphrase and the broker encryption key from the protected VPS `.env` / secret manager.
- **Disaster recovery limitation:** this workflow retains encrypted backups on the VPS only. It does **not** yet replicate them to private off-host object storage. This is an interim development-stage safeguard, not complete disaster recovery; configure and test an independently permissioned off-host copy before commercial launch.

### Restoring the India database

Use the matching `stocknova-in-<UTC timestamp>.dump.enc` file and verify its HMAC/decrypt it using the same steps above (changing the filename). Run the restore commands through the India Compose project so the US database is not touched:

```bash
cd ~/stocknova
compose=(docker compose -p stocknova-in --env-file /root/stocknova-in/.env -f docker-compose.yml -f deploy/india-staging/compose.caps.yml)
"${compose[@]}" exec -T postgres pg_restore --list < /tmp/stocknova-restore.dump
"${compose[@]}" exec -T postgres sh -c 'createdb -U "$POSTGRES_USER" stocknova_in_restore'
"${compose[@]}" exec -T postgres sh -c 'pg_restore -U "$POSTGRES_USER" -d stocknova_in_restore --no-owner' < /tmp/stocknova-restore.dump
```

Restore to a separate database first. Do not use production replacement commands until the restored database and application have been checked.

### Restoring

On the VPS, from `cd ~/stocknova`. Obtain the backup passphrase and the correct `BROKER_ENCRYPTION_KEY` through the approved secret manager; do not put either value in shell history or logs.

1. **Decrypt and verify an encrypted archive** into a temporary file with restrictive permissions:

   ```bash
   umask 077
   export BACKUP_ENCRYPTION_KEY
   backup=~/stocknova-backups/stocknova-us-YYYYMMDDTHHMMSSZ.dump.enc
   hmac_key="$(printf 'stocknova-backup-integrity-v1:%s' "$BACKUP_ENCRYPTION_KEY" | openssl dgst -sha256 -binary | openssl base64 -A)"
   expected="$(cat "$backup.hmac")"
   actual="$(openssl dgst -sha256 -hmac "$hmac_key" "$backup" | awk '{print $NF}')"
   test -n "$expected" && test "$actual" = "$expected" || { echo "Backup integrity check failed"; exit 1; }
   openssl enc -d -aes-256-cbc -pbkdf2 -iter 600000 \
     -pass env:BACKUP_ENCRYPTION_KEY -in "$backup" -out /tmp/stocknova-restore.dump
   docker compose -p stocknova exec -T postgres pg_restore --list < /tmp/stocknova-restore.dump | head
   ```

2. **Safest: restore into a separate database** and inspect it before touching production:

   ```bash
   docker compose -p stocknova exec -T postgres sh -c 'createdb -U "$POSTGRES_USER" stocknova_restore'
   docker compose -p stocknova exec -T postgres sh -c 'pg_restore -U "$POSTGRES_USER" -d stocknova_restore --no-owner' < /tmp/stocknova-restore.dump
   ```

3. **Replace the production database** only after validating the separate restore and taking a fresh backup. Stop the backend so nothing writes during the restore, restore with `--clean`, then start it again:

   ```bash
   docker compose -p stocknova stop backend
   docker compose -p stocknova exec -T postgres sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner' < /tmp/stocknova-restore.dump
   docker compose -p stocknova start backend
   rm -f /tmp/stocknova-restore.dump
   unset BACKUP_ENCRYPTION_KEY
   ```

   The backend runs `alembic upgrade head` on start, so a dump from an older schema is migrated forward automatically. Confirm that the restored application can decrypt broker credentials before switching traffic.

## 7. HTTPS

The VPS's host nginx already terminates TLS for the other apps on that server; StockNova is served as one more site on it, with a Let's Encrypt certificate that certbot renews automatically:

- `https://<domain>/` serves the frontend container.
- `https://<domain>/api/*` serves the backend container, with the `/api` prefix stripped. That includes the `/ws/*` WebSocket channels. The backend runs with `--root-path /api` (`API_ROOT_PATH`), so the URLs it generates carry the prefix.
- nginx sets `X-Forwarded-Proto: https`, which the broker connect endpoint requires.

### Turning it on

1. **DNS:** create an `A` record `<domain> -> 145.223.90.247` at the registrar, and wait until it resolves.
2. **On the VPS as root**, after the change is deployed (`git pull` has brought in `deploy/`):

   ```bash
   cd /root/stocknova && bash deploy/enable_https.sh enable <domain> <email for Let's Encrypt>
   ```

   The script:
   - checks DNS;
   - installs only the `stocknova` nginx site, with `nginx -t` before every reload and the site removed again if the test fails;
   - runs `certbot --nginx`, which adds TLS and the HTTP-to-HTTPS redirect;
   - sets `VITE_API_BASE_URL`, `VITE_WS_BASE_URL`, `CORS_ORIGINS` and `API_ROOT_PATH` in `.env` (backed up first);
   - rebuilds the backend and frontend;
   - verifies `https://<domain>/` and `/api/health`.
3. **Sign in at `https://<domain>/`** and check the app.
4. **Close plain HTTP:**

   ```bash
   bash deploy/enable_https.sh lock-ports
   ```

   This binds `BACKEND_BIND`/`FRONTEND_BIND` to `127.0.0.1`, so ports 8100 and 8180 answer only on the server itself. nginx is then the only way in, which also makes its `X-Forwarded-Proto` header trustworthy.
5. **Point the external uptime check at HTTPS:** set the repository variables `PUBLIC_BACKEND_HEALTH_URL=https://<domain>/api/health` and `PUBLIC_FRONTEND_URL=https://<domain>/`.

Until step 2 runs, nothing changes: the bind and root-path settings default to the current behavior.

## 8. India staging (MARKET=IN)

A separate StockNova India test stack runs on the same VPS as production, deployed only by hand: **Actions → Deploy India staging → Run workflow** (`.github/workflows/deploy-in.yml`). Pick a branch with `ref`, or tick `logs_only` to just see its status and logs.

- **Where:** frontend `http://<VPS>:8280`, API `http://<VPS>:8200`. The host comes from the repository variable `INDIA_STAGING_HOST` and defaults to the VPS IP.
- **Isolation:**
  - Compose project `stocknova-in`, with its own containers, network and database volume.
  - Production (`stocknova`, `~/stocknova`) and the other apps on the host are never touched.
  - Hard caps in `deploy/india-staging/compose.caps.yml`: about 1 GB of memory and 1.75 CPUs in total.
- **Config:** `/root/stocknova-in/.env` is created on the first run with generated secrets, which are never printed. Edit that file on the server to change anything, then re-run the workflow.
- **Data:** the free Yahoo NSE/BSE feed (`EOD_PROVIDER=yahoo_india`), for testing only. The backend refuses it when `ENV=production`. Accounts are separate from production: register a new user on staging.
- **Removing it:** `docker compose -p stocknova-in down` stops it. Adding `-v` also deletes its database.
