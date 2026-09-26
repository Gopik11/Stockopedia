# StockNova Frontend

React + Vite + TypeScript + Tailwind frontend for the portfolio intelligence platform. Talks to the
FastAPI backend in [`../backend`](../backend).

## 1. Architecture Overview

**Layering**, outside-in:

- `pages/` — one component per route, composed from domain components + hooks. No direct `fetch` calls.
- `components/` — three groups:
  - `layout/` — `AppLayout` (sidebar + topbar shell), `Sidebar`, `Topbar`.
  - `ui/` — presentational, domain-agnostic primitives (`Card`, `Button`, `Table`, `StatTile`, `Spinner`, `ErrorBanner`). These know nothing about portfolios or trades.
  - `portfolio/`, `analytics/`, `ai/` — domain components that render typed API data and are wired to hooks by their parent page, not internally.
- `hooks/` — one file per backend module (`usePortfolio`, `useMarketData`, `useAnalytics`, `useAi`), all built on the generic `useAsync` hook for GET-style loading/error/data state, plus small imperative `submit`/`compute`/`generate` hooks for POST-style actions.
- `api/` — a single `apiRequest` client (auth header injection, JSON/FormData handling, typed errors) and one typed module per backend router (`portfolio.ts`, `marketData.ts`, `analytics.ts`, `ai.ts`), mirroring `backend/app/*/router.py` exactly.
- `auth/` — `AuthContext` + `AuthProvider` (real JWT session, backed by the backend's `/auth/*` endpoints), `useAuth`, `ProtectedRoute`.

**Data flow:** page → hook → `api/<module>.ts` → `apiRequest` → backend. A hook never talks to `fetch` directly, and a page never imports `api/*` directly — this keeps the network layer swappable (e.g. for React Query later) without touching pages.

**Auth (Phase 4 — real, not a stub):** `AuthProvider.login(email, password)` calls `POST /auth/login`, then `GET /auth/me` to populate the current user, and stores `{ access_token, refresh_token, user }` under the `stocknova.auth` `localStorage` key. `register(email, password)` calls `POST /auth/register`, which already returns the created user alongside the token pair, so no follow-up `/auth/me` call is needed there. `apiRequest` reads the stored access token and attaches `Authorization: Bearer <token>` to every request; on a 401 it transparently calls `POST /auth/refresh` once and retries the original request with the new access token, clearing stored auth (forcing a re-login) only if the refresh itself is rejected. `ProtectedRoute` calls `useAuth().isAuthenticated()` (true when a current user is loaded) rather than just checking for a token string. WebSocket connections read the stored access token and append it as `?token=` on the socket URL, since browsers can't set custom headers during the WS handshake — see `hooks/useWebSocketChannel.ts`.

**Why localStorage writes happen synchronously inside `AuthProvider`, not in a `useEffect`:** `login()` needs to call `authApi.me()` immediately after storing tokens, and reading `localStorage` reactively via an effect would risk that follow-up call racing ahead of the write (an effect scheduled after the state update, rather than the update itself, isn't guaranteed to run before the very next line of code). `applyAuth()` writes to `localStorage` directly, then calls `setState` — so by the time `login()`'s next `await` runs, the token is already persisted.

**Concurrent 401s share one refresh call:** `api/client.ts` keeps a module-level `refreshPromise` — if several requests 401 around the same time (e.g. a page firing off multiple hooks' fetches at once), only the first triggers `POST /auth/refresh`; the rest await that same in-flight promise instead of each starting their own refresh (and racing to write different tokens to storage).

**Scenario Simulator:** the backend has no `/scenario` endpoint, so this page computes a uniform price-shock impact client-side from live `/portfolio/positions` data. It's isolated in `ScenarioSimulatorPage` so it can be swapped for a real backend call later without touching other pages.

**AI Console:** wired to the real `POST /ai/summary/{account_id}` endpoint. The "Ask a Question" panel is a visible placeholder — the backend's `ai` service is rule-based summary generation only today, not conversational.

**Holdings and Dashboard now show real current value and P&L, not just cost basis.** Flagged directly against a real brokerage's holdings screen, which shows invested/current value, unrealized P&L, and day P&L — this app's Holdings page originally showed only symbol/quantity/avg cost/cost value, nothing about what the position is worth *today*. `hooks/usePortfolio.ts`'s `usePositionsSummary(accountId)` calls the new `GET /portfolio/positions/summary` (see the backend README's Holdings design notes) and both `HoldingsPage` and `DashboardPage` now use it in place of the old `usePositions`. Five summary `StatTile`s (Invested Value, Current Value, Unrealised P&L, Day's P&L, Realised P&L) sit above `PositionsTable`, which now renders LTP, Day Chg %, Current Value, and P&L per row (green/red via a new optional `StatTile`/table `valueClassName`), falling back to "—" for a symbol with no ingested price history rather than a fabricated number. "Day's P&L" is captioned `"vs. most recent ingested close, not live intraday"` directly on the page — this app has no real-time feed tied to arbitrary held symbols, so it says so rather than implying it does. "Realised P&L" shows "—, not tracked yet" rather than a fabricated figure — this codebase doesn't record cost basis at the moment of each historical sale, so a correct realized-gain number isn't derivable without a backend schema change (see the backend README for the exact gap).

**Buy/Sell quick actions open a manual-entry modal, not an order-execution flow.** Clicking a row's Buy/Sell button (`onQuickTrade(symbol, tradeType)` on `PositionsTable`) opens a new, small `components/ui/Modal.tsx` over a `TradeForm` prefilled via `initialSymbol`/`initialTradeType` (remounted with a `key` change — the simplest way to push new initial values into an otherwise-uncontrolled form without lifting all of its state up). Submitting it calls the exact same `handleTradeSubmit` the page's own always-present "Record a Trade" card uses, and closes the modal on success. This is a deliberate seam for a future real trading-platform integration: today `onQuickTrade` only ever opens the manual form, but a broker connection (this app already has an Alpaca client under `app/broker` for pulling positions/trades — not yet for placing orders) could later swap in a "place a real order" flow behind the same Buy/Sell buttons without changing `PositionsTable`'s API — manual entry would stay available as a fallback for anything not tracked by a connected broker.

**Stock Detail page (`/stock/:symbol`) — a per-symbol drill-down, reached by clicking a symbol in `PositionsTable`.** Requested directly: "past performance, future predictions, technical chart, whatever industry standard for an advanced system." Built entirely by composing existing, already-real endpoints — no new backend code was needed:
- **Header** — current price and today's change from the held position if there is one (`usePositionsSummary`), Buy/Sell buttons opening the same manual-entry `Modal` pattern as `HoldingsPage`, using the `accountId` carried in the URL's `?accountId=` query param (set by `PositionsTable`'s new link, so the detail page always knows which account's position it's showing).
- **Technical chart** — real ingested `PriceHistory` (`hooks/useMarketData.ts`'s new `usePriceHistory(symbol)`) rendered with the existing `ForecastLineChart`, with a client-side 1M/3M/6M/1Y/All period toggle for the *displayed* chart only — the predictive computations below always use the full available history, matching how "My Holdings" mode already feeds the six predictive pages.
- **Past performance** — total return computed client-side from the price series (no API call needed), plus real trailing annualized volatility (`useVolatility` → `POST /analytics/volatility`) and real max drawdown (`useDrawdown` → `POST /analytics/drawdown`) — the exact same Phase 1 stateless endpoints the Analytics page already uses, just fed this symbol's real prices instead of pasted text.
- **Future predictions** — real GARCH/EGARCH/EWMA volatility forecast, regime classification + Kalman-smoothed trend, and ML direction signal (`useVolatilityForecast`/`useRegimeDetection`/`useMLSignals`, the same hooks `VolatilityForecastPage`/`RegimeDetectionPage`/`MLSignalsPage` use), all gated behind one explicit "Run Full Analysis" button rather than auto-firing — consistent with every other predictive page's "user-initiated compute" convention, and avoiding training a fresh GARCH/ML model on every single page visit. Deliberately does **not** draw a fabricated "predicted price" line on the chart — this backend forecasts volatility, regime, and direction *probability*, never a price target, and the page doesn't pretend otherwise.
- **Backtested model accuracy** — the real, persisted walk-forward backtest result for this symbol if one exists (`useBacktest`, `GET /backtesting/results` filtered client-side to this symbol), plus a "Run Backtest" button scoped to just this one symbol (`runBacktest([symbol])`).
- **Deeper analysis** — plain links out to the full Volatility Forecast / Regime Detection / ML Signals pages for a multi-symbol view.

**A real bug this page's own verification caught — and a lesson about diagnosing through the whole stack, not just the API layer:** clicking "Run Backtest" against the real seed-portfolio account returned a `500` after a long real wait, and the browser only showed `net::ERR_FAILED`. The frontend code was correct; the real cause was three pending Alembic migrations (`weekly_reports`, `optimization_results`, `backtest_results`) that had never been applied to the dev database being tested against — see the backend README's Database section for the full diagnosis and fix (`alembic upgrade head`). Worth knowing if you ever see a predictive-page feature fail with a vague 500 after a suspiciously long wait: check `alembic current` vs `alembic heads` before assuming the frontend or the request payload is wrong.

**Every chart now has a hover crosshair, a point marker, and a value/label tooltip — flagged directly ("the charts doesn't have any coordinates or indicators").** Both hand-rolled SVG chart components (`predictive/ForecastLineChart.tsx`, used everywhere a forecast/trend series is drawn, and `market/LiveLineChart.tsx`, used on Live Market) previously drew a bare polyline with no axis, no gridlines, and no way to read an exact value off the curve. Both now:
- Show static **Max/Min range labels** above the chart at all times (no hover needed) — the cheapest possible "indicator," and the first thing addressing "no coordinates at all."
- Track mouse position via `onMouseMove` on the `<svg>`, converting the event's `clientX` into the chart's internal `viewBox` coordinate space via `getBoundingClientRect()` (the chart is rendered at an arbitrary CSS width but always plots in a fixed logical `viewBox`, e.g. `0 0 480 100` — the conversion has to account for that scale difference), then rounding to the nearest data-point index.
- Draw a dashed vertical crosshair line and a small circular marker at the hovered point, and render an HTML tooltip (absolutely positioned over the chart, not inside the SVG, so its text isn't subject to `viewBox` scaling) showing the exact value and a label for that point.
- Clear all of it on `onMouseLeave`.

`ForecastLineChart` takes two new optional props — `labels?: string[]` (e.g. real dates; falls back to `"Point N"` / `"Forecast +N"` for the dashed forecast region when omitted) and `valueFormatter?: (value: number) => string` (defaults to `.toFixed(2)`) — so the same component gives a sensible tooltip whether it's plotting raw prices, a volatility percentage, or a beta forecast. Wired with real labels/formatters at the highest-value call sites: `StockDetailPage`'s technical chart (real ingested dates, `$`-formatted price) and its GARCH/EGARCH forecast and Kalman-trend charts, and `VolatilityForecastPage`'s four volatility charts (all `%`-formatted). Every other existing caller keeps working unchanged with the generic default formatter, since both new props are optional. `LiveLineChart` needed no new props — it already carries a real timestamp per point, so its tooltip shows the exact price and the same Eastern-time-formatted timestamp already used elsewhere on that page.

Covered by two new test files (`tests/components/ForecastLineChart.test.tsx`, `tests/components/LiveLineChart.test.tsx`) that mock `SVGElement.prototype.getBoundingClientRect` (jsdom returns an all-zero rect by default, which the hover handler deliberately no-ops on) and fire real `mousemove`/`mouseleave` events to assert the tooltip shows the correct value/label at a known coordinate and disappears on leave — not just that the component renders.

**The two horizontal bar-chart components got the same treatment, requested as an explicit follow-up.** `attribution/GroupAttributionChart.tsx` (used on 9 pages — attribution, alpha, factor drift, feature importances, rebalancing weights, and more) and `factors/FactorExposureChart.tsx` (Factor Model's portfolio exposure bars) already showed each bar's exact value as static text next to it, so the gap here wasn't "no coordinates" so much as **no way to see a truncated label in full, and no visual confirmation of which row you're reading** in a tall list of bars. Both components now track a `hovered: string | null` (the group/factor key) via `onMouseEnter`/`onMouseLeave` on each row (no pixel-position math needed here, unlike the line charts — a bar is one big hoverable target, not a continuous curve) and, while hovered:
- Bold the row's label (useful specifically for `GroupAttributionChart`'s `truncate`d 32-unit-wide label column — a long asset/factor name that's visually cut off with an ellipsis can still be read in full via the tooltip).
- Ring-highlight the bar itself.
- Show the same dark floating tooltip style as the line charts, anchored below the row, repeating the full label and the exact value.

Verified live against the real 50-stock seed portfolio's Factor Model page (not just the unit tests): hovering the "value" factor's exposure bar showed a tooltip with the full 3-decimal figure (`-2.328`) versus the row's own rounded 2-decimal display (`-2.33`) — confirmed via direct DOM inspection after a real simulated hover, since the moving crosshair made screenshot capture unreliable in this session. Two new test files (`tests/components/GroupAttributionChart.test.tsx`, `tests/components/FactorExposureChart.test.tsx`) fire real `mouseEnter`/`mouseLeave` events and assert the tooltip's label/value both appear and disappear correctly. `predictive/MLSignalGauge.tsx` (the third bar-style component, a two-segment up/down probability gauge) was deliberately left alone — both its values are always fully visible as static text with no truncation, so there's no equivalent gap to close there.

**The two grid components — `analytics/CorrelationMatrix.tsx` and `performance/MLConfusionMatrix.tsx` — followed as a direct next request.** Both already showed a value in every cell, so again the real gap wasn't "no coordinates" but **no derived context, and no way to trace a cell back to which row/column it belongs to in a large grid**:
- `CorrelationMatrix` now tracks a `hovered: { row, col } | null`. Hovering a cell bolds *both* its row header and its column header (a lightweight row/column "crosshair" — genuinely useful once a portfolio has more than 4-5 symbols and the grid stops fitting in a glance), ring-highlights the exact cell, and shows a tooltip reading `"{rowSymbol} × {colSymbol}"` plus the correlation at 4-decimal precision — one more digit than the cell's own rounded 2-decimal display. Verified live against the real 50-stock seed portfolio's Factor Model page: hovering a cell showed `market × size` / `0.2740` in the tooltip against a rounded `0.27` in the grid.
- `MLConfusionMatrix` now tracks which of the four cells (`tp`/`fp`/`fn`/`tn`) is hovered and shows a tooltip with the full label and **the cell's share of the total evaluated calls** (e.g. `"3 calls (30.0% of total)"`) — a real, previously-uncalculated statistic, not a repeat of what's already on screen (only the grand total across all four cells was shown before, never a per-cell percentage).

Both use the same row/cell-level `onMouseEnter`/`onMouseLeave` technique as the bar charts (no pixel-position math needed for a grid of discrete cells) and the same dark floating-tooltip visual style as every other chart in this pass. Two new test files (`tests/components/CorrelationMatrix.test.tsx`, and hover cases added to the existing `tests/components/MLConfusionMatrix.test.tsx`) assert the tooltip's exact content on hover and its removal on `mouseLeave`. `MLConfusionMatrix`'s live verification was **not** completed against real data in this session — its data source (`SignalPerformance`'s evaluation pipeline) needs signals to have existed for at least a day before they can be evaluated against a realized outcome, which isn't something a single session can manufacture on demand; the hover logic itself is identical to `CorrelationMatrix`'s (proven live) and is covered by passing unit tests, but this is flagged honestly rather than claimed as verified when it wasn't.

**Factor Model's "Instrument Betas" table got the same tooltip treatment, via a new small reusable `components/ui/HoverValue.tsx`.** Unlike the bar/grid components above, `factors/FactorTable.tsx` is a plain data table (built on the shared `Table` component) with no natural place to track hover state per-cell without either modifying `Table.tsx` itself (which every table in the app uses) or duplicating the tooltip JSX a sixth time. `HoverValue` wraps just the numeric cell content in a small hoverable `<span>` with its own local state — a genuinely reusable unit at this point (this is the fifth-plus occurrence of the identical "hover shows a fuller-precision value" pattern), so introducing it now for a new consumer is justified, but the four already-built, already-tested chart components from earlier in this pass were deliberately **not** retrofitted to use it — that would be pure churn on working, verified code for no functional gain. Each cell now shows one more decimal of precision on hover (`0.68` → `0.6823` for a beta, `0.0012` → `0.001234` for alpha) plus explicit context (`"AAPL — market beta"`), so a reader doesn't have to cross-reference the row/column headers to know what they're looking at. Covered by `tests/components/FactorTable.test.tsx`.

**Volatility charts now have real date axes, hover tooltips carrying both the date and the volatility value, and a plain-English "calm/moderate/elevated/turbulent" summary underneath — requested as a follow-up enhancement, not just "add tooltips."** Targeted every chart whose y-axis is a volatility figure: all four charts on `VolatilityForecastPage`, `StockDetailPage`'s combined GARCH/EGARCH forecast chart, and `DailyIntelligencePage`'s "Forward Volatility History" chart.
- **Real dates in "My Holdings" mode:** `GET /predict/portfolio_data/{account_id}` now also returns `dates_by_symbol` (see the backend README) — real ISO calendar dates aligned 1:1 with `prices_by_symbol`. Any trailing/rolling series derived from that price history (EWMA, rolling realized volatility, a 20-day GARCH history window, ...) always ends on the *same* most-recent date the price history does, so labeling it with `fullDateArray.slice(-derivedSeries.length)` lines up correctly regardless of the specific window size used to compute that series — a robust technique that sidesteps hardcoding rolling-window constants in the frontend. "Paste Data" mode still has no real dates (pasted numbers aren't dated), so it correctly keeps `ForecastLineChart`'s existing index-based `"Point N"` fallback rather than fabricating one.
- **A real, pre-existing backend unit bug found while wiring this up — since fixed at the source, not worked around.** `predictive.volatility_forecast.forecast_garch`/`forecast_egarch` used to return *per-period (daily)* volatility, while the `ewma_series`/`rolling_series` they're charted next to (and every other volatility figure in the app) are *annualized* — plotting them together as originally written produced a chart with a jarring ~16x (`√252`) drop at the history/forecast boundary, and a plain-English summary computed from the raw forecast value would have been wildly, misleadingly wrong (e.g. reporting "calm" at 1.5% when the real annualized figure is closer to 24%, "moderate"). This was first patched here as a documented frontend-only workaround (multiplying the GARCH/EGARCH forecast arrays by `Math.sqrt(252)` before charting), but the backend bug was real and already affected shipped features beyond these two pages — Daily Intelligence's "Volatility Forecast" stat tile was showing ~1.6% next to "Forward Volatility"'s ~24% for the same asset, and the Signal Intelligence "Volatility Forecast Error" panel's GARCH/EGARCH-vs-realized comparison was systematically off by the same ~16x. Both `forecast_garch` and `forecast_egarch` now annualize internally (see the backend README's matching note), matching the `periods_per_year: int = 252` convention `ewma_volatility`/`rolling_realized_volatility` already used — so the frontend `ANNUALIZATION_FACTOR` workaround in `VolatilityForecastPage.tsx` and `StockDetailPage.tsx` has been removed; both pages now chart `garch_forecast`/`egarch_forecast` straight from the API response. Verified live: the GARCH/EGARCH forecast panels on `VolatilityForecastPage` now sit in the same 20-35% band as EWMA/rolling history (no discontinuity), and Daily Intelligence's "Volatility Forecast" tile now reads 24.3% next to "Forward Volatility"'s 26.1% for the same asset, instead of the previous ~16x mismatch.
- **`components/predictive/VolatilitySummary.tsx`** is the new shared summary component: `describeVolatilityLevel(annualizedVolatility)` buckets a real annualized figure into calm (<15%), moderate (15-30%), elevated (30-50%), or turbulent (≥50%) — bands loosely calibrated to historical broad-equity volatility (long-run average ~15-20%, "elevated" during real stress above 30%, "turbulent" at crisis-level readings above 50%, e.g. 2008/2020), explicitly documented as an intuitive heuristic for a normal investor, not a precise technical regime classification. Each of the six targeted charts feeds it that *specific chart's own* current-level figure (EWMA's `ewma_current`, rolling's last value, each forecast's near-term annualized value, Daily Intelligence's latest `forward_volatility`) rather than one copy-pasted summary repeated six times.
- Verified live against the real 50-stock seed portfolio: `VolatilityForecastPage` in "My Holdings" mode showed real dates on hover (e.g. `19.17% / 2026-06-01`), a forecast-region hover showed `24.55% / Forecast +5` (a plausible annualized figure sitting naturally inside the chart's own displayed Max/Min range, confirming the annualization fix), and `StockDetailPage`'s combined chart likewise showed a real date (`37.86% / 2026-08-11`) with a correctly-scaled Max/Min range (`17.99%`–`37.86%`, no discontinuity).

**Phase 2 pages** (Factor Model, Attribution, Optimization, Alerts & Health, AI Daily Briefing) call genuinely new backend endpoints (`/analytics/factors`, `/attribution`, `/optimize`, `/health`, `/alerts`, `/ai/daily_briefing`), all of which are stateless on the backend — they take return series, weights, and prices directly in the request body rather than reading from the database (see the backend README's "Phase 2 design note" for why). Consequently these pages take that same data as pasted/structured text input (same `"SYMBOL: v1, v2, ..."` pattern the Phase 1 Analytics page uses for correlation), rather than pulling it from a store automatically. Where it's cheap to do so (Factor Model, Alerts & Health) a button pulls live position weights from `/portfolio/positions` into that input. The Daily Briefing page currently posts illustrative sample figures — wiring in the other three pages' real results needs a shared client-side store (e.g. lifting state to a context, or a small state library), which is a reasonable next step but out of scope here.

**Factor Model's on-page copy was rewritten after real user confusion — "why doesn't this use my portfolio?" is a fair question the page didn't answer.** `analytics.factors.generate_synthetic_factor_returns` returns a deterministic *synthetic* series for five textbook factors (`DEFAULT_FACTOR_NAMES = ["market", "size", "value", "momentum", "quality"]`, see the backend README) since this app has no live subscription to a real factor-data vendor (Barra, Fama-French, etc.) — only the technical caption "a deterministic synthetic model" said so, which doesn't tell a non-technical user what the page is *for* or which half of it ("Load Weights from Positions") is actually real. Replaced with a plain-language info box: what a factor model is for (explaining returns via exposure to broad market forces, not just which stocks you own), which part is real today (position weights) vs. synthetic (the factor returns themselves and why), and a link to `/predict/factors` (Factor Forecast, under Predictive Intelligence) for the sibling page that computes real betas against real ingested price history instead — with the honest caveat left implicit there too (that page's "market" factor is its own equal-weighted proxy, not a real published index, per its own on-page copy).

**Phase 3 — real-time layer:** three WebSocket-backed pages (Live Market, Live Risk Monitor, AI Live Monitor) plus one REST-backed page (Broker Sync).
- `hooks/useWebSocketChannel.ts` is the one piece of real WebSocket plumbing — connects, tracks `connected`/`error` state, keeps the last `maxMessages` parsed frames, reconnection is *not* implemented (a closed socket just reports `connected: false`; refreshing the page reconnects). `useMarketStream`, `useRiskStream`, and `useAIStream` are thin, channel-specific adapters over it that know how to tell a channel's "snapshot" message (sent once right after connecting) apart from its steady-state push messages.
- **Live Market** (`/live-market`) connects to `/ws/market` for a price ticker + per-symbol sparkline charts, and to `/ws/alerts` for drift badges — both channels, same page, independent sockets. Each price tick now also carries `exchange` and `market_open` (from the backend's `is_us_equity_market_open()`), and `useMarketStream` derives a per-symbol `meta` map (`exchange`, `marketOpen`, `lastUpdated`) from it; `PriceTicker` and `LiveLineChart` render the exchange name, a live "● Market Open"/"○ Market Closed" badge, and the tick's timestamp formatted in the exchange's own timezone (`Intl.DateTimeFormat` with `timeZone: "America/New_York"`, e.g. "Sep 17, 9:56 PM EDT") rather than a raw ISO string or no timestamp at all — the gap this closes was flagged directly (the page previously showed just a symbol and a price, nothing that told you what market it was, whether it was open, or when the price was from).
- **`LiveLineChart` now shows the real `%` range, because its line is visually misleading on its own:** the polyline's y-axis always rescales to fill the chart between whatever `min`/`max` price appear in the visible window — a $0.30 wiggle over 60 ticks draws exactly as dramatically as a $30 one, so a viewer looking only at the line shape can't tell "market closed, prices barely moving" (see the backend's dampened `EXTENDED_SESSION_VOLATILITY` in its Phase 3 design notes) from "market open, real movement." Flagged directly from a screenshot where every chart looked equally volatile regardless of the "Market Closed" badges sitting right above them. Fixed by computing `(max - min) / min` and printing it as `Range: 0.31%` under the chart, next to the timestamp — the line's shape is unchanged (still auto-scaled, which is the normal, useful convention for a sparkline), but the actual scale is no longer hidden.
- **Live Risk Monitor** (`/risk-monitor`) is `/ws/alerts` alone, split into factor-drift / correlation-spike / full-feed views using the existing `AlertsList` component from Phase 2.
- **AI Live Monitor** (`/ai-live-monitor`) combines a live `/ws/ai` feed with one REST call to `GET /ai/live_monitor` on mount, so the page shows the most recent commentary and risk events immediately instead of a blank state until the next tick.
- **Broker Sync** (`/broker-sync`) is plain REST (`POST /broker/connect`, `/broker/sync_positions`, `/broker/sync_trades`) — no socket involved. The form now states that credentials are encrypted before storage (Fernet symmetric encryption) and scoped to the caller's own account only, matching the backend's Phase 4 `broker_credentials` table — no longer the Phase 3 in-memory, wiped-on-restart caveat.

**Predictive intelligence pages** (Volatility Forecast, Regime Detection, Factor Forecast, Correlation & Stress, ML Signals, Predictive Portfolio Risk, AI Predictive Insights) call the six new stateless `/predict/*` endpoints plus `/ai/predictive_insights`, consolidated into one `api/predictive.ts` module and one `hooks/usePredictive.ts` file (six hooks, one per endpoint — mirroring how `useAnalytics.ts` bundles several related hooks per router). Charts reuse a new generic `ForecastLineChart` (a solid line for history, a dashed continuation for the forecast — used for EWMA/rolling/GARCH/EGARCH volatility, the Kalman trend line, and per-instrument beta-drift forecasts) and the existing `GroupAttributionChart`/`Table`/`CorrelationMatrix` components rather than one-off charts per page. AI Predictive Insights follows the same "illustrative sample payload" pattern as the Phase 3 Daily Briefing page — a real call to a real endpoint, with sample input standing in for what a shared store would eventually assemble from the other six pages.

**"My Holdings" vs. "Paste Data" — the six predictive pages default to real data now, not just pasted text:** originally every one of them *only* took prices/returns as pasted structured text (`"SYMBOL: v1, v2, ..."`), since the backend endpoints are stateless and don't read from a database — the one remaining "paste data in" workflow left in an app that otherwise runs on real ingested data. Each page now has a "My Holdings" / "Paste Data" toggle next to an `AccountSelector`, backed by a new `hooks/usePortfolioData.ts` (calling `GET /predict/portfolio_data/{account_id}`, the same real aligned return series `DailyIntelligencePipeline` generates daily signals from — see the backend README). Picking an account switches the page to "My Holdings" automatically:
- **Volatility Forecast, Regime Detection, ML Signals** (single-`prices`-array endpoints) show a symbol chip row built from `portfolioData.symbols` in place of the textarea; running the forecast uses `portfolioData.prices_by_symbol[selectedSymbol]`.
- **Factor Forecast, Correlation & Stress, Predictive Portfolio Risk** (multi-symbol endpoints) replace both textareas with a one-line summary ("Using real returns for N held symbols: ...") and run directly against `portfolioData.returns_by_symbol` / `.weights` / `.factor_returns`. Correlation & Stress's shock symbol/percentage stay editable in both modes, since those are scenario parameters, not data — the shock-symbol field switches from a free-text input to a `<select>` scoped to the held symbols once in holdings mode.

"Paste Data" mode (the original textarea-based flow, sample data included) is always still available — for a symbol not currently held, or when no held symbol has enough ingested history yet (`portfolioData.min_history_length`, currently 35 days) — the page says so explicitly rather than silently falling back.

**On the ML/deep-learning scope:** the backend's `/predict/signals` endpoint is backed by scikit-learn tree ensembles (Random Forest, Gradient Boosting) and Isolation Forest for anomaly detection — not LSTM/GRU/TCN/Transformer sequence models, which were deliberately not built. See the backend README's predictive-layer design notes for the full reasoning (dependency risk on this environment, and the more fundamental problem of training a deep sequence model on the small single-request data windows this architecture works with).

**Daily Intelligence dashboard** (`/daily-intelligence`) is the one page in this app backed by real, persisted, DB-scoped data rather than pasted structured text — `GET /intelligence/today`/`/history` read `Signal` rows the backend's daily pipeline already computed and stored, so the page only needs an account selector, not a data-entry form. `hooks/useDailyIntelligence.ts` fetches today's signals, history, and the `/ai/daily_intelligence` narrative together, and also opens a `/ws/intelligence` socket via the same `useWebSocketChannel` used everywhere else — when a `daily_signals_ready` event arrives, it re-fetches automatically rather than requiring a manual refresh. Per-asset panels (Regime, Volatility, ML Signals) key off an asset selector chip row built from that day's signals, defaulting to the first one. The Predictive Portfolio Risk panel shows only what's actually in a `Signal` row (forward volatility, expected drawdown) plus a cross-asset forward-volatility bar chart — the full NxN forward-covariance *heatmap* needs a live returns matrix the per-asset `signals` table doesn't store, so that panel links out to the existing `/predict/portfolio-risk` page instead of faking a mismatched data shape.

**Signal Intelligence dashboard** (`/signal-intelligence`, Phase 5) is the accuracy/alpha-scoring counterpart to Daily Intelligence — also real, persisted, DB-scoped data, following the same "account selector + asset chip row" shape. `hooks/useSignalPerformance.ts` fetches `/performance/today`, `/performance/history`, `/performance/metrics`, `/performance/alpha`, and `/ai/alpha_analyst` together, and opens `/ws/performance` via the same `useWebSocketChannel`, re-fetching on `signal_performance_ready` exactly like the daily-intelligence page does on `daily_signals_ready`. Its eight panels:
- **Accuracy Overview** — hit-rate, forecast-error, and alpha-score line charts over time for the selected asset, built from `signal_metrics`/`signal_performance` history (reusing `ForecastLineChart`).
- **Signal Leaderboard** — `components/performance/AlphaLeaderboard.tsx`, every evaluated asset ranked by `alpha_1d` with a `TierBadge` (Tier 1/2/3), following the same styling convention as `RegimeBadge`.
- **Real Backtest Validation** — `hooks/useBacktest.ts` (`GET /backtesting/results`, `POST /backtesting/run`, capped at the first 5 tracked assets per run to match the backend's per-request symbol limit) feeding a `Table` of symbol, hit rate, "beats random"/"beats always-up" (green "Yes" / red "No"), sample size, and date range — this is the one panel on this page whose numbers come from `backend/app/backtesting/walk_forward.py`'s real walk-forward backtest against actually-ingested price history, not from the app's own internally-tracked rolling alpha score. It reports the honest result even when unflattering (see the backend README's backtesting design notes) rather than only showing metrics that make the signal look good.
- **Regime-Specific Performance** — hit rate by realized regime (`analysis.regime_performance`), reusing `GroupAttributionChart` rather than a bespoke chart, since the data shape (`Record<string, number>`) already matches it exactly.
- **Factor Drift Accuracy** — per-asset factor-drift tracking error, also via `GroupAttributionChart`. The panel copy is upfront that this platform's factor model tracks a single "market" factor today (see the backend README), so "factor-specific" here means per-asset, not per-sector or per-style.
- **ML Signal Performance** — precision/recall stat tiles plus `components/performance/MLConfusionMatrix.tsx`, a real 2×2 grid built from the backend's actual TP/FP/FN/TN counts (`metrics_json.ml_confusion_matrix`) — deliberately not a chart built from precision/recall alone, which are two scalars that can't reconstruct four independent counts.
- **Volatility Forecast Error** — GARCH vs EWMA vs EGARCH forecast error comparison (`metrics_json.volatility_model_errors`), via `GroupAttributionChart`.
- **Portfolio-Level Alpha** — total alpha contribution per asset (aggregated client-side from `/performance/history`) plus a rolling alpha-contribution line chart for the selected asset.

A ninth "AI Alpha Analyst" card renders the `/ai/alpha_analyst` narrative and its top alpha contributors, in the same style as Daily Intelligence's "Actionable Insights" card.

**Weekly Report dashboard** (`/weekly-report`, Phase 6) follows the same "account selector, real persisted data, no data-entry form" shape as Daily/Signal Intelligence. `hooks/useWeeklyReport.ts` fetches `/reports/latest`, `/reports/history`, and `/ai/weekly_report` together, and opens `/ws/reports` via the same `useWebSocketChannel`, re-fetching on `weekly_report_ready` exactly like the other two dashboards re-fetch on their own ready events. Its six panels, all reading from the single nested `report` object `GET /reports/latest` returns (see the backend README's "Weekly report JSON schema" section for the exact shape):
- **Weekly Summary** — total return, volatility change, dominant regime, and alpha score change as `StatTile`s.
- **Top Contributors** — best/worst assets from `report.contributors`, via `GroupAttributionChart` (its top and bottom entries merged into one `Record<string, number>` — the component already colors positive vs. negative bars) plus a plain best/worst list underneath for exact figures.
- **Signal Performance** — weekly hit rate, weekly alpha, and ML precision/recall as `StatTile`s, sourced from `report.signal_performance` (the week-scoped figures — see the backend's design notes on why these deliberately differ from the Signal Intelligence dashboard's 90-day rolling numbers).
- **Risk & Regime** — stress-event and correlation-spike counts, expected-drawdown change, and a `Table` of the week's regime transitions (`report.risk_and_regime.regime_transitions`).
- **Factor Drift** — the week's average drift score plus a per-asset `GroupAttributionChart` of `report.factor_drift.drift_by_asset`.
- **AI Weekly Analyst** — the `/ai/weekly_report` narrative, its "top 3 things to know this week" and recommended actions as lists, plus the regime outlook and risk commentary sentences.

A small "Report History" card lists past weeks' date ranges and total returns underneath, when more than one report exists. **Deliberately no PDF download button anywhere on this page** — Part 4 of the Phase 6 spec keeps `GET /reports/latest/pdf` backend-only; `api/reports.ts` doesn't even define a call for it, so there's nothing here to wire up. Fetch the PDF directly (`curl`, or a browser hitting the authenticated URL) per the backend README's manual-testing section.

**Portfolio Optimization dashboard** (`/portfolio-optimization`, Phase 7) — real, DB-backed data like Daily/Signal Intelligence and Weekly Report, but with one interactive control the others don't have: a method selector (Mean-Variance / Risk Parity / Factor-Aware / Regime-Aware / ML-Enhanced) next to the "Run Optimization" button, since which allocation method to run is a real per-request choice, not just a refresh trigger. `hooks/usePortfolioOptimization.ts` fetches `/optimization/latest`, `/optimization/history`, and `/ai/allocation_analyst` together (no WebSocket here — the Phase 7 spec doesn't ask for a live-update channel the way Phase 5/6 did, so none was added). Its five panels, all reading from the single `GET /optimization/latest` result object (see the backend README's design notes for the exact shape):
- **Optimal Allocation** — current vs. optimal weights as two side-by-side `GroupAttributionChart`s, plus a note listing any held asset excluded from the optimized universe (no usable price history yet).
- **Risk Metrics** — expected return/volatility/drawdown/Sharpe as `StatTile`s, the portfolio's net market-beta factor exposure, the regime context and its risk-aversion adjustment note, and whether an optional risk target was met.
- **Alpha-Informed Allocation** — a `Table` of every optimized asset's rolling alpha score next to its resulting optimal weight, making the ML/alpha influence on the allocation visible at a glance.
- **Rebalancing** — turnover and estimated cost as `StatTile`s, plus a `Table` of every required trade (asset, action, current/target weight, weight change, dollar trade value) from `result.rebalance`.
- **AI Allocation Analyst** — the `/ai/allocation_analyst` narrative (rationale, risk/factor commentary, regime alignment) and its ranked top recommended adjustments as a list.

**A real naming collision this phase's own verification caught and fixed:** the Phase 7 spec asked for `api/optimization.ts`, a `useOptimization()` hook, and an `OptimizationPage` — all three names already existed for Phase 2's stateless `/analytics/optimize` page (paste-return-data-and-optimize, still at `/optimize`, unchanged). Writing the new files under those names would have silently overwritten Phase 2's page and hook — which is exactly what happened on the first pass, caught only because `npm test`/`tsc -b` immediately failed on a duplicate `OptimizationConstraintsInput` type identifier. Phase 2's `api/optimization.ts`, `hooks/useOptimization.ts`, `pages/OptimizationPage.tsx`, and the `OptimizationConstraintsInput`/`OptimizationObjective`/`OptimizationResponse` types were restored exactly as they were (verified against the still-intact `components/optimization/ConstraintsForm.tsx`/`OptimizationResult.tsx` they depend on, and the sibling `AttributionPage`/`FactorModelPage` pattern), and Phase 7's new engine was given distinctly-named files instead: `api/portfolioOptimization.ts`, `hooks/usePortfolioOptimization.ts`, `pages/PortfolioOptimizationPage.tsx` (route `/portfolio-optimization`), and a `PortfolioOptimizationConstraints` type. The lesson embedded in the code comments at each renamed spot: check for an existing file/export of the same name before writing, especially for a generic noun like "Optimization" that a much earlier phase might already have claimed.

**Data Validation page** (`/data-validation`, Phase 0 — the backend's "generate the data before deployment" prep phase, not a numbered feature phase, hence its low route/nav position despite being the last one added). `hooks/useLiveData.ts` fetches `GET /live_data/status` on mount and calls `POST /live_data/run_ingestion` from the "Run Ingestion" button, refreshing the same status list from that call's response — no separate re-fetch needed. Unlike every other dashboard page, there's no account selector: `PriceHistory` is global, shared market data (see the backend README's design notes), not scoped to a portfolio, so the same status table is identical for every user. Three cards below the summary `StatTile`s: a `Table` of every ticker's row count/date range/missing-day count/status, a per-ticker validation-errors list, and a per-ticker missing-days list — all driven directly by the same `TickerStatus[]` array, no separate endpoint per panel.

**Phase 4 — authentication + multi-tenancy pages:** `LoginPage` was rewritten from the Phase 1 stub into a real email/password form wired to `AuthContext.login()`, showing an `ErrorBanner` on failure and redirecting to `location.state.from` (the page the user was trying to reach) on success. `RegisterPage` is new, following the identical shape but calling `register()`. Both are public routes (no `ProtectedRoute` wrapper); every other route in `router.tsx` is unchanged but now actually enforces auth, since `ProtectedRoute` checks a real JWT-backed session instead of a stub token. `Topbar` now shows the authenticated user's real email (`currentUser?.email`) instead of a hardcoded username. No other page changed — they were already calling `apiRequest`, which now attaches a real bearer token instead of a stub one.

**Stock Detail's "Company Overview" panel is the app's first genuinely real LLM-backed feature.** Every existing `ai/*`-flavored panel in this app (Daily Briefing, the various Analyst narratives) is a template rendering numbers already in the database — none of them actually call an LLM. "What does this company do, what are its main products, what industry is it in" can't honestly be a template: the database has no company-description dataset at all. `hooks/useAi.ts`'s new `useCompanySynopsis(symbol)` auto-fetches (no button — it loads the moment a symbol is selected, same as the price chart) from `GET /ai/company_synopsis/{symbol}` (see the backend README), which makes a real, cached Anthropic API call grounded in the instrument's real symbol/name/sector. The panel shows a loading spinner, the plain-English synopsis, or an honest `ErrorBanner` (e.g. "no ANTHROPIC_API_KEY configured") — never fabricated placeholder text when the feature is unavailable.

**Model Portfolio Builder (`/model-portfolio`) is the app's largest single feature addition this pass — a from-scratch model portfolio built from a stated investor profile, not a rebalance of anything already held.** The seven profiling questions map directly onto real backend behavior, not just UI copy:
- **Investment amount + frequency, time horizon, risk tolerance, return expectations, liquidity tolerance** are collected as a simple form (this app's established pattern for structured input, same as every "paste data" predictive page) and sent to `POST /model_portfolio/build`; risk tolerance is the one that actually drives the allocation math (see the backend README's `RISK_PROFILES` note).
- **Preferred sectors / sectors to avoid** are chip toggles built from `GET /model_portfolio/sectors` — the real, currently-classified sectors in the database — rather than a hardcoded list, so the UI can never offer a sector the backend can't actually screen by.
- **Free-text "other notes"** (ethical preferences, "prefer stable income", etc.) are passed through to the narration layer as descriptive context only — the UI says so directly next to the field, rather than implying a hard filter that doesn't exist.
- **Company size and dividend-vs-growth** (two selects, added as a direct follow-up once the backend gained real fundamentals data — see below) sit between questions 5 and 6, explicitly labeled "(real market cap)" / "(real dividend data)" so it's clear these are genuine filters, not decoration.

Results render as one card per holding (`HoldingCard`): weight and dollar allocation, colored momentum/volatility/regime/valuation badges (green/red/neutral by the label's own wording — "strengthening"/"calm"/"modest" vs. "weakening"/"elevated"), a market-cap-bucket badge (with the real dollar figure, formatted `$4.9T`/`$6.7B`/`$303M`) and a dividend-status badge (with the real yield when present), and the three narrated sentences (why it fits, trend/volatility summary, allocation rationale) — all sourced from the backend's real, grounded facts per the backend README's `model_portfolio` design notes, not invented by the frontend. Above the holdings, a summary card shows expected return/volatility and any universe notes (e.g. symbols excluded for thin history, or by the cap/dividend filter); below them, an honest "what this system can't do" disclosure (now just sentiment and ethical/ESG — see the backend README for why even ESG was ruled out by a live check, not assumed) and the exact, required disclaimer text — both rendered verbatim from the API response, not paraphrased client-side, since the disclaimer's exact wording is a compliance requirement, not just informational copy.

**Onboarding & Guidance (`/guide`) explains the platform itself, and is deliberately built as mostly-static content plus one grounded LLM call, not a chatbot improvising from scratch.** `hooks/useModuleGuides()` fetches `GET /onboarding/guides` — eight collapsible cards (`ModuleGuideCard`, one per required topic: volatility, trend, optimizer, sector filtering, model portfolio generation, signals/hints, risk scoring, regime classification), each showing what it does, why it matters, how to interpret it, what high/low values imply, and its real limitations, sourced entirely from the backend's static, accurate reference content (see the backend README's `onboarding` design note for why static beats generated here). Below that, an "Ask a Question" panel (`useAskQuestion()`, `POST /onboarding/ask`) lets a user ask anything in their own words; each answer renders with its own required disclaimer directly underneath, in its own dedicated `<QaTurn>` block — never appended into the answer text itself, matching how the Model Portfolio Builder's disclaimer is rendered as a separate, verbatim field rather than paraphrased or blended into narration.

**Alerts & Health (`/alerts`) gained a "Real Alert Delivery" card, turning the page's existing stateless check into something proactive.** Every alert on this page used to only exist as a manually-triggered, request/response computation — `useHealthCheck()`'s "Run Health Check" button, still there, still stateless. `useRunAlertNotifications()` (`POST /alerts/run_now`) is different: it evaluates real, current conditions across *all* of the caller's accounts from their actual holdings and ingested price history (no request body to fill in), and — if the backend has real SMTP credentials configured (see the backend README) — emails anything newly triggered. The same check also runs automatically once a day in the background; this button exists for testing or an immediate check without waiting for the scheduled run, and the card says so explicitly rather than implying every page load re-checks silently.

**Benchmark Comparison (`/benchmark`) answers a question the rest of this app structurally couldn't: "how did I do vs. the market?"** Every existing "market" reference elsewhere (the Model Portfolio Builder's risk-parity math, the six predictive pages' synthetic `factor_returns["market"]`) is an equal-weighted average of *your own* held symbols — a documented, deliberate stand-in used because this app has no real index feed, not the actual market. This page is grounded in a real one instead: pick an account and a benchmark symbol (SPY/QQQ quick-picks, or type any ingested symbol), and `GET /performance/benchmark/{account_id}` returns the account's real cost-basis-weighted cumulative return next to the benchmark's real cumulative return over the same real, date-aligned period, plus beta and correlation computed the ordinary statistical way from those two real return series. A new `components/performance/ComparisonLineChart.tsx` (built for this, since `ForecastLineChart` is shaped for one series continuing into a forecast, not two independent series sharing one axis) plots both lines with a shared hover tooltip and a small color-coded legend. The plain-English summary underneath (`describeResult()`) translates the beta/correlation numbers into the same investor-friendly language as the rest of this app — "swung more than," "closely tracked" — rather than leaving a reader to interpret a raw coefficient.

## 2. Folder Structure

```
frontend/
  package.json
  vite.config.ts
  tailwind.config.ts
  postcss.config.js
  tsconfig.json / tsconfig.app.json / tsconfig.node.json
  index.html
  .env.example
  src/
    main.tsx
    App.tsx
    router.tsx
    index.css
    vite-env.d.ts
    api/
      client.ts
      types.ts
      portfolio.ts
      marketData.ts
      analytics.ts
      ai.ts
      factors.ts
      attribution.ts
      optimization.ts
      alerts.ts
      broker.ts
      predictive.ts
      intelligence.ts
      auth.ts
      performance.ts
      reports.ts
      portfolioOptimization.ts
      liveData.ts
      backtesting.ts
      modelPortfolio.ts
      onboarding.ts
    auth/
      AuthContext.tsx
      AuthProvider.tsx
      useAuth.ts
      ProtectedRoute.tsx
    hooks/
      useAsync.ts
      usePortfolio.ts
      useMarketData.ts
      useAnalytics.ts
      useAi.ts
      useFactors.ts
      useAttribution.ts
      useOptimization.ts
      useAlerts.ts
      useWebSocketChannel.ts
      useMarketStream.ts
      useRiskStream.ts
      useAIStream.ts
      useBroker.ts
      usePredictive.ts
      usePortfolioData.ts
      useDailyIntelligence.ts
      useSignalPerformance.ts
      useWeeklyReport.ts
      usePortfolioOptimization.ts
      useLiveData.ts
      useBacktest.ts
      useModelPortfolio.ts
      useOnboarding.ts
      useBenchmark.ts
    components/
      layout/{AppLayout,Sidebar,Topbar}.tsx
      ui/{Card,Button,Spinner,ErrorBanner,StatTile,Table,Modal,HoverValue}.tsx
      portfolio/{AccountSelector,PositionsTable,TradeForm,CsvUploadForm}.tsx
      analytics/{VolatilityCard,DrawdownChart,CorrelationMatrix}.tsx
      ai/{SummaryPanel,DailyBriefingPanel,LiveCommentaryFeed}.tsx
      factors/{FactorExposureChart,FactorTable}.tsx
      attribution/{GroupAttributionChart,ContributionTable}.tsx
      optimization/{ConstraintsForm,OptimizationResult}.tsx
      alerts/{HealthScoreCard,AlertsList}.tsx
      market/{PriceTicker,LiveLineChart,RiskDriftIndicators}.tsx
      broker/{BrokerConnectForm,SyncStatusLog}.tsx
      predictive/{ForecastLineChart,RegimeBadge,MLSignalGauge,VolatilitySummary}.tsx
      performance/{TierBadge,AlphaLeaderboard,MLConfusionMatrix,ComparisonLineChart}.tsx
    pages/
      LoginPage.tsx
      RegisterPage.tsx
      DashboardPage.tsx
      HoldingsPage.tsx
      StockDetailPage.tsx
      AnalyticsPage.tsx
      ScenarioSimulatorPage.tsx
      AiConsolePage.tsx
      FactorModelPage.tsx
      AttributionPage.tsx
      OptimizationPage.tsx
      AlertsHealthPage.tsx
      DailyBriefingPage.tsx
      LiveMarketPage.tsx
      BrokerSyncPage.tsx
      LiveRiskMonitorPage.tsx
      AiLiveMonitorPage.tsx
      VolatilityForecastPage.tsx
      RegimeDetectionPage.tsx
      FactorForecastPage.tsx
      CorrelationStressPage.tsx
      MLSignalsPage.tsx
      PredictivePortfolioRiskPage.tsx
      AIPredictiveInsightsPage.tsx
      DailyIntelligencePage.tsx
      SignalIntelligencePage.tsx
      WeeklyReportPage.tsx
      PortfolioOptimizationPage.tsx
      DataValidationPage.tsx
      ModelPortfolioBuilderPage.tsx
      GuidancePage.tsx
      BenchmarkComparisonPage.tsx
    tests/
      setupTests.ts
      components/{Card,PositionsTable,TradeForm,AlphaLeaderboard,MLConfusionMatrix,ForecastLineChart,LiveLineChart,GroupAttributionChart,FactorExposureChart,CorrelationMatrix,FactorTable,ComparisonLineChart}.test.tsx
      api/client.test.ts
      hooks/{usePortfolio,useWebSocketChannel,useMarketStream,usePredictive,usePortfolioData}.test.tsx
      pages/{DailyIntelligencePage,LoginPage,RegisterPage,SignalIntelligencePage,WeeklyReportPage,PortfolioOptimizationPage,DataValidationPage,VolatilityForecastPage,CorrelationStressPage,HoldingsPage,StockDetailPage,ModelPortfolioBuilderPage,GuidancePage,AlertsHealthPage,BenchmarkComparisonPage}.test.tsx
      auth/{AuthProvider,ProtectedRoute}.test.tsx
```

## 3. Integration Steps

### Prerequisites
- Node.js 20+ and npm

### Setup

```bash
cd frontend
npm install
copy .env.example .env
```

`VITE_API_BASE_URL` defaults to `http://localhost:8000` if `.env` is missing, matching the backend's default `uvicorn` address. `vite.config.ts` also proxies `/portfolio`, `/market_data`, `/analytics`, `/ai`, `/alerts`, `/health`, `/docs`, and `/openapi.json` to `http://localhost:8000` — a same-origin fallback path if you point `VITE_API_BASE_URL` at a relative path instead of an absolute URL. `VITE_WS_BASE_URL` (default `ws://localhost:8000`) is the equivalent for the three WebSocket hooks — Vite's dev proxy does *not* cover WebSocket upgrades here, so this must point directly at the backend's real host/port, not through the proxy.

### Run

```bash
npm run dev
```

Opens at `http://localhost:5173`.

### Connect to the backend

1. Start the backend per [`backend/README.md`](../backend/README.md) (`uvicorn app.main:app --reload`).
2. Make sure the backend's `CORS_ORIGINS` (in `backend/.env`) includes `http://localhost:5173` — the shipped `backend/.env.example` already does.
3. Register a new account on `/register` (or log in on `/login` if you already have one — see the Auth section above), then use the sidebar to reach any page. Unlike the old Phase 1 stub, credentials are checked for real against the backend; an unregistered email or wrong password gets a real error.

**Important:** the backend uses `uvicorn --reload`, which watches `.py` files for changes and restarts automatically — but if you've had a backend instance running from before a set of route changes landed, confirm it actually picked them up (e.g. `curl http://127.0.0.1:8000/openapi.json` and check the route list) and restart it manually if not, since a stale process serving old routes will 404 on new endpoints.

### API endpoints used

| Frontend module | Backend route |
| --- | --- |
| `api/portfolio.ts` | `GET/POST /portfolio/accounts`, `GET /portfolio/positions`, `GET /portfolio/positions/summary`, `GET/POST /portfolio/trades`, `POST /portfolio/ingest/csv` |
| `api/marketData.ts` | `GET /market_data/price/{symbol}`, `GET /market_data/fx`, `GET /market_data/sector/{symbol}`, `POST /market_data/price_history/ingest`, `GET /market_data/price_history/{symbol}` (also now used by `hooks/useMarketData.ts`'s `usePriceHistory`, for `StockDetailPage`'s technical chart) |
| `api/analytics.ts` | `POST /analytics/volatility`, `POST /analytics/drawdown`, `POST /analytics/correlation` |
| `api/factors.ts` | `POST /analytics/factors` |
| `api/attribution.ts` | `POST /analytics/attribution` |
| `api/optimization.ts` | `POST /analytics/optimize` |
| `api/alerts.ts` | `POST /alerts`, `POST /analytics/health` |
| `api/ai.ts` | `POST /ai/summary/{account_id}`, `POST /ai/daily_briefing`, `GET /ai/live_monitor` |
| `api/broker.ts` | `POST /broker/connect`, `POST /broker/sync_positions`, `POST /broker/sync_trades` |
| `useMarketStream` / `useRiskStream` / `useAIStream` | `WS /ws/market`, `WS /ws/alerts`, `WS /ws/ai` |
| `api/predictive.ts` | `POST /predict/volatility`, `/regime`, `/factors`, `/stress`, `/signals`, `/portfolio_risk`; `GET /predict/portfolio_data/{account_id}` |
| `api/ai.ts` (predictive) | `POST /ai/predictive_insights` |
| `api/intelligence.ts` | `GET /intelligence/today`, `GET /intelligence/history`, `POST /intelligence/run_now` |
| `api/ai.ts` (daily intelligence) | `GET /ai/daily_intelligence` |
| `useDailyIntelligence` | `WS /ws/intelligence` |
| `api/auth.ts` | `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `GET /auth/me` |
| `api/performance.ts` | `GET /performance/today`, `GET /performance/history`, `GET /performance/metrics`, `GET /performance/alpha`, `POST /performance/run_now` |
| `api/ai.ts` (alpha analyst) | `GET /ai/alpha_analyst` |
| `useSignalPerformance` | `WS /ws/performance` |
| `api/reports.ts` | `GET /reports/latest`, `GET /reports/history`, `POST /reports/run_now` |
| `api/ai.ts` (weekly analyst) | `GET /ai/weekly_report` |
| `useWeeklyReport` | `WS /ws/reports` |
| `api/portfolioOptimization.ts` | `POST /optimization/run`, `GET /optimization/latest`, `GET /optimization/history` |
| `api/ai.ts` (allocation analyst) | `GET /ai/allocation_analyst` |
| `api/liveData.ts` | `GET /live_data/status`, `POST /live_data/run_ingestion` |
| `api/backtesting.ts` | `GET /backtesting/results`, `POST /backtesting/run` |

**All REST routes above now require a bearer token** (attached automatically by `apiRequest` from stored auth) **and both WebSocket hooks now connect with `?token=<access_token>`** (attached automatically by `useWebSocketChannel`) — this is transparent to every page/hook that was already using `apiRequest`/`useWebSocketChannel`; nothing outside `api/client.ts` and `hooks/useWebSocketChannel.ts` needed to change to support it.

### Usage example: running an optimization from `usePortfolioOptimization`

```tsx
const { latest, runOptimization, runningOptimization } = usePortfolioOptimization(accountId);

// Later, e.g. from a button's onClick:
await runOptimization("risk_parity", { max_weight: 0.4, cash_buffer: 0.05 });
// `latest` (and `history`/`analysis`) refresh automatically once the run completes —
// no separate re-fetch call needed, same pattern as every other run-now-style hook
// in this app (`useDailyIntelligence.runNow`, `useSignalPerformance.runNow`, etc.).
```

`method` is any of `"mean_variance" | "risk_parity" | "factor_aware" | "regime_aware" | "ml_enhanced"`; `constraints` is optional and every field in it is optional — see the backend README's constraints list for what each one does.

### Adding an authenticated page

Nothing to do beyond wrapping the route in `<ProtectedRoute>` in `router.tsx` — every `apiRequest` call already attaches the current access token and retries once through a refresh on a 401, and every `useWebSocketChannel`-based hook already appends `?token=`. A new page only needs its own `api/*` module and hook, following the existing pattern; auth is handled entirely by the shared client/hook layer, not per-page.

### How to register a new WebSocket hook

Add a `path` to `useWebSocketChannel<YourMessageType>("/ws/your-channel")` in a new hook file, following `useRiskStream.ts` as the simplest example (it just needs to tell a channel's one-time "snapshot" wrapper message apart from steady-state pushes — usually by checking for a property only the snapshot has, not a `type` string field, since a payload's own `type` field can collide with the wrapper's — see the comment in `useRiskStream.ts`). No router or provider changes needed; each hook owns its own socket.

## 4. Test Instructions

Tests use Vitest + React Testing Library with a jsdom environment (configured in `vite.config.ts`). No backend or network access is required — hook tests mock the `api/*` modules and API-client tests mock `fetch` directly.

```bash
cd frontend
npm install
npm test
```

- `tests/components/Card.test.tsx` — presentational rendering.
- `tests/components/PositionsTable.test.tsx` — the empty-state message; a row with real market data shows LTP, current value, and P&L (+%); a row with `has_price_data: false` falls back to "—" for LTP/day-change rather than crashing or showing a fabricated value; clicking a row's Buy/Sell button calls `onQuickTrade` with that row's symbol and the right side.
- `tests/pages/HoldingsPage.test.tsx` — with `usePortfolio`'s hooks mocked: clicking a position row's Sell button opens a modal titled "Sell AAPL" with the trade form prefilled, and submitting it (queries scoped with `within(dialog)` since the page's own always-present "Record a Trade" form renders the same field placeholders) calls the trade-create mock with the right symbol/side/quantity/price and closes the modal on success.
- `tests/pages/StockDetailPage.test.tsx` — rendered via a real `MemoryRouter`/`Routes`/`Route` (not a bare render) so `useParams`/`useSearchParams` actually parse `/stock/AAPL?accountId=1`, with every data hook mocked (including `useCompanySynopsis`, added for the "Company Overview" panel — see the design note below): the header/position/chart/company-overview text all render with a real client-computed total return; clicking "Run Full Analysis" calls all five compute functions (`useVolatility`, `useDrawdown`, `useVolatilityForecast`, `useRegimeDetection`, `useMLSignals`) with this symbol's real price array and the regime/ML/volatility panels render from the results — the mocked hooks use a small `useStatefulMock()` helper (real `useState` wrapping the mock `compute` function) rather than a static return, since a hook mock that always returns `data: null` would never prove the "results actually reach the page after compute resolves" behavior this test exists to check; the persisted backtest result for this symbol renders, and "Run Backtest" calls `runBacktest([symbol])`; the Buy modal opens prefilled and submits with the `accountId` taken from the URL query param, not a prop.
- `tests/components/TradeForm.test.tsx` — user-event driven form submission and error display.
- `tests/api/client.test.ts` — `apiRequest`'s auth header injection and `ApiError` mapping from a failed response.
- `tests/hooks/usePortfolio.test.tsx` — `useAccounts` loading/success/error states via `renderHook`.
- `tests/hooks/useWebSocketChannel.test.tsx` — connect/message/close/error handling against a fake in-memory `WebSocket` class (stubbed via `vi.stubGlobal`), no real socket or backend involved.
- `tests/hooks/useMarketStream.test.tsx` — the channel-specific logic on top of that: merging a snapshot message into `prices`, then applying a live tick and building per-symbol `history`, plus deriving the per-symbol `meta` (`exchange`/`marketOpen`/`lastUpdated`) from a tick that carries `exchange`/`market_open`.
- `tests/hooks/usePredictive.test.tsx` — `useVolatilityForecast` against a mocked `predictiveApi.volatility`: the compute function is called with the right payload, `data` is populated on success, and `error` is populated (with `data` staying `null`) on failure. The other five predictive hooks follow the identical `useCallback` + try/catch/finally shape, so this one test covers the pattern; per-page component tests for the seven original stateless pages weren't added, consistent with Phase 2/3 (which also tested the shared hook/API pattern rather than every stateless page individually) — two of the six later got the "My Holdings" wiring covered directly (see below) once that made each page's own logic, not just the shared hook shape, worth testing.
- `tests/hooks/usePortfolioData.test.tsx` — with `predictiveApi.portfolioData` mocked: skips the network call entirely and returns `null` data when `accountId` is `null`; fetches and exposes real portfolio data once an account id is provided; surfaces a request failure as `error` without leaving stale data behind.
- `tests/pages/VolatilityForecastPage.test.tsx` — representing the three single-`prices`-array pages: defaults to "Paste Data" mode (textarea visible) with no account selected; selecting an account (via a mocked `usePortfolioData` returning one real held symbol) switches to "My Holdings", shows the symbol chip, and running the forecast calls `compute` with that symbol's real `prices_by_symbol` array, not the pasted sample text.
- `tests/pages/CorrelationStressPage.test.tsx` — representing the three multi-symbol pages: selecting an account with two real held symbols shows the "Using real returns and cost-basis weights for 2 held symbols" summary in place of the textareas, and running the simulation calls `compute` with the real `returns_by_symbol`/`weights` plus the auto-selected first held symbol as the (still-editable) shock symbol.
- `tests/pages/DailyIntelligencePage.test.tsx` — renders the full dashboard with `useAccounts` and `useDailyIntelligence` mocked (no backend/WebSocket involved), and asserts all seven panel headings plus representative data (regime badge text, an actionable insight, a summary line) actually appear. This is the one page that got a full render test rather than just a hook test, since it's the one page assembling seven panels' worth of conditional rendering logic from a single data shape — the higher-value thing to verify here.
- `tests/auth/AuthProvider.test.tsx` — via a small `TestConsumer` component reading `useAuth()`, with `api/auth` mocked: starts unauthenticated with nothing in storage, `login()` stores both tokens and fetches/exposes the current user via `authApi.me()`, `register()` populates the current user immediately from the register response (no extra `/auth/me` call), `logout()` clears both state and `localStorage`, and `refreshAccessToken()` updates the stored access token in place.
- `tests/auth/ProtectedRoute.test.tsx` — with `useAuth` mocked: renders its children when `isAuthenticated()` is true, redirects to `/login` when it's false.
- `tests/pages/LoginPage.test.tsx` — with `useAuth` mocked: a successful submit calls `login(email, password)` with the typed values; a rejected `login()` call surfaces its error message via `ErrorBanner`.
- `tests/pages/RegisterPage.test.tsx` — the same two cases for `register(email, password)`, including the "account already exists" error path.
- `tests/api/client.test.ts` — extended for Phase 4 with two new cases beyond the existing bearer-header/`ApiError`-mapping tests: a 401 triggers exactly one `POST /auth/refresh` call and a single retry of the original request with the new access token (asserted via `fetchMock.mock.calls`, three total fetches), and a 401 whose *refresh* is itself rejected clears stored auth entirely rather than retrying again.
- `tests/components/AlphaLeaderboard.test.tsx` — the empty-state message, one row rendered per ranked asset with its `TierBadge` and alpha scores, and a `null` `alpha_7d` rendering as an em dash rather than crashing.
- `tests/components/MLConfusionMatrix.test.tsx` — the empty-state message when all four counts are zero, and all four raw counts (plus the total) rendering correctly from a real backend-shaped `ml_confusion_matrix` object; hovering a cell shows a tooltip with that cell's count and its share of the total (`"3 calls (30.0% of total)"`), cleared on `mouseLeave`.
- `tests/components/CorrelationMatrix.test.tsx` — the placeholder message with no result; every cell's rounded value renders without hovering; hovering a cell shows a tooltip with the `"RowSymbol × ColSymbol"` pair and the value at 4-decimal precision (one more digit than the cell's own display), cleared on `mouseLeave`.
- `tests/components/FactorTable.test.tsx` — the empty-state message; each cell's rounded value (2 decimals for a beta, 4 for alpha) renders without hovering; hovering a cell shows a tooltip with `"{symbol} — {factor} beta"` (or `"— Alpha"`) and the value at one more decimal of precision, cleared on `mouseLeave`.
- `tests/components/ForecastLineChart.test.tsx` — the not-enough-data message under 2 points; static Max/Min range labels render even without hovering; a `mousemove` at a known pixel position (with `SVGElement.prototype.getBoundingClientRect` mocked, since jsdom's real implementation returns an all-zero rect the hover handler intentionally ignores) shows a tooltip with the correct value and label for the nearest point; `mouseleave` clears it; a hovered point inside the dashed forecast region gets a distinct `"Forecast +N"` label, and a custom `valueFormatter` is honored in the tooltip.
- `tests/components/LiveLineChart.test.tsx` — the same hover contract, but asserting the tooltip shows the real per-tick price and its real Eastern-time-formatted timestamp rather than a generic index-based label.
- `tests/components/GroupAttributionChart.test.tsx` — the empty-state message; both a positive and a negative bar's value render as static text without hovering; `mouseEnter`/`mouseLeave` on a row show and then hide a tooltip repeating that row's label and value.
- `tests/components/FactorExposureChart.test.tsx` — the empty-state message; a positive and a negative exposure both render their raw (non-percentage) value; hovering shows a tooltip with the factor name and the value at 3-decimal precision (one more digit than the row's own always-visible 2-decimal display), and it clears on `mouseLeave`.
- `tests/pages/SignalIntelligencePage.test.tsx` — with `useAccounts`, `useSignalPerformance`, and `useBacktest` mocked: all nine cards render (the eight spec panels plus the AI Alpha Analyst card), the leaderboard's tier badge and confusion-matrix counts appear, the AI narrative text appears, and the Real Backtest Validation panel shows a real, unflattering result (45.3% hit rate, both "No"s for beats-random/beats-always-up, 459 days tested) mirroring the actual AAPL backtest finding rather than a rosy placeholder — the same "one full-dashboard render test rather than per-panel tests" call Daily Intelligence made, for the same reason (one page assembling many panels' worth of conditional rendering from a single data shape is the higher-value thing to verify here).
- `tests/pages/WeeklyReportPage.test.tsx` — with `useAccounts` and `useWeeklyReport` mocked: all six spec panels render plus the week's date-range line, contributor and factor-drift assets appear in both the chart data and the plain best/worst lists, the regime transition shows up in the Risk & Regime table, and the AI Weekly Analyst narrative/recommended-action text appears. One assertion (`getAllByText(/risk-on/)`) had to be loosened from a single-match `getByText` during verification, since the dominant regime appears both in a `StatTile` and inside the AI narrative's regime-outlook sentence — a real instance of the same "mocked data makes a string appear twice" issue any of these dashboard tests can hit, not specific to this page.
- `tests/pages/PortfolioOptimizationPage.test.tsx` — with `useAccounts` and `usePortfolioOptimization` mocked: all five spec panels render, both current-vs-optimal weight charts and the alpha-informed allocation table show the optimized assets, the rebalancing table shows both a BUY and a SELL action, and the AI Allocation Analyst narrative and top-recommended-adjustments text appear. Named `PortfolioOptimizationPage.test.tsx`, not `OptimizationPage.test.tsx` — see the naming-collision note above; Phase 2's `OptimizationPage` has no dedicated test of its own (consistent with Phase 2/3's stateless pages generally not getting one, per the note on `usePredictive.test.tsx` above), so there was nothing to collide with there, but the page/hook/api files it imports needed the distinct names to exist at all.
- `tests/pages/DataValidationPage.test.tsx` — with `useLiveData` mocked: the summary `StatTile`s total correctly across tickers, the per-ticker status table shows both a "Valid" and an "Issues Found" row, the validation-errors card shows the failing ticker's error text, the missing-days card shows the flagged date, and the "Run Ingestion" button renders. Not called for by the Phase 0 spec (Part 5 only lists backend tests for this phase, since Part 4's frontend page is marked optional) but added anyway, consistent with every other dashboard page in this app getting at least one render test.
- `tests/pages/ModelPortfolioBuilderPage.test.tsx` — with `useModelPortfolioSectors`/`useModelPortfolioBuilder` mocked: all seven numbered profile questions render, clicking a sector chip and submitting calls `build()` with the right request shape (including `preferred_sectors`, and `cap_preference`/`dividend_preference` defaulting to `"any"`); selecting the company-size and dividend/growth dropdowns submits those real preferences; and — once a portfolio comes back — each holding's symbol, momentum/volatility/valuation badges, cap-bucket and dividend-status badges, and narration text render, along with the universe notes, the (shortened) unsupported-preferences disclosure, and the exact required disclaimer text.
- `tests/pages/GuidancePage.test.tsx` — with `useModuleGuides`/`useAskQuestion` mocked: every module's title renders collapsed with its body hidden, and clicking one expands it to reveal that module's real content; asking a question calls `ask()` with the typed text and renders the resulting Q/A turn with its own disclaimer text directly underneath, distinct from the answer itself.

- `tests/pages/AlertsHealthPage.test.tsx` — with `useAlerts` mocked (a stateful mock for `useRunAlertNotifications`, following the same `useState`-wrapped-mock pattern `StockDetailPage.test.tsx` established, since a static mock could never prove the "results actually reach the page after the call resolves" behavior): clicking "Check & Email Real Alerts Now" calls the real-check endpoint, and the newly-found alerts render afterward.
- `tests/components/ComparisonLineChart.test.tsx` — the not-enough-overlapping-data message under 2 points; the two-series legend renders; a `mousemove` at a known pixel position shows a tooltip with both series' real values (using a custom formatter) and the shared date label; `mouseleave` clears it.
- `tests/pages/BenchmarkComparisonPage.test.tsx` — SPY is the default benchmark symbol, and clicking the QQQ quick-pick or typing a custom one updates the selection; submitting calls `compare()` with the selected account and symbol; once a comparison comes back, the chart title, total/excess-return and beta stat tiles, and the plain-English summary (including its "closely tracked" correlation phrasing) all render from the real response values.

I also verified the real thing end-to-end outside this sandboxed test/preview setup: a raw Python `websockets` client connected to the actual running backend's `/ws/market` and received a correctly-shaped snapshot message — see the backend README's Phase 3 test section for that script. (Note: if you're checking this in a sandboxed browser preview rather than a real browser, raw WebSocket connections to a different port than the dev server's may not be proxied through — that's a preview-tooling limitation, not an app bug; a real browser pointed at `http://localhost:5173` with the backend running on `:8000` connects directly.)

Type-check and production build:

```bash
npm run build
```
