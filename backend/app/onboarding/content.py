"""Static, curated reference content for the Onboarding & Guidance Assistant.

Unlike `app.ai.company_synopsis` or `app.model_portfolio.narration`, this content
is not personalized or time-sensitive — it explains StockNova's own, already-built
mechanics, which are fixed facts this codebase already knows precisely (the real
thresholds, formulas, and labels used elsewhere in the app), not something that
needs generating per request. Writing it once, accurately, here is more honest
and more reliable than asking an LLM to improvise a description of this app's own
math every time — an LLM has no way to know this app's specific 15%/30%/50%
volatility bands or its risk-tolerance-to-optimizer-objective mapping unless told,
and telling it means writing this content anyway. `service.answer_question` reuses
this exact content as the grounding context for free-form follow-up questions, so
a user asking something not covered by a section still gets an answer consistent
with these same real facts, not a generic textbook one.

Every entry mirrors real, shipped behavior — cross-reference file is noted per
module for anyone updating this alongside the underlying code.
"""

MODULE_GUIDES: list[dict] = [
    {
        "key": "volatility",
        "title": "Volatility Analytics (EWMA, GARCH, EGARCH, Rolling Realized Volatility)",
        "what_it_does": (
            "Measures how much a price has been swinging around, and estimates how much it's likely to keep "
            "swinging in the near future. StockNova computes this four different ways: EWMA (a weighted "
            "average that reacts quickly to recent moves), Rolling Realized Volatility (a simple trailing "
            "window average), and two forecasting models, GARCH and EGARCH, which project volatility forward "
            "a few periods based on how volatility has clustered historically."
        ),
        "why_it_matters": (
            "Volatility is the plainest, most direct measure of how bumpy the ride is likely to be for a "
            "given holding or portfolio. A high-volatility stock can swing a lot in both directions over a "
            "short period; a low-volatility one tends to move more gradually. Understanding this helps size "
            "expectations for how much a position's value might move day to day."
        ),
        "how_to_interpret": (
            "All four figures are shown as an annualized percentage (e.g. 24% means the stock's return has "
            "historically varied by roughly that much per year, statistically speaking). EGARCH additionally "
            "distinguishes upside from downside moves, since some assets swing harder on the way down than "
            "the way up. StockNova buckets any annualized volatility figure into four plain-English bands: "
            "calm (under 15%), moderate (15-30%), elevated (30-50%), and turbulent (50% or more) — these "
            "bands are a rough, investor-friendly guide loosely calibrated to long-run broad-equity norms, "
            "not a precise scientific classification."
        ),
        "high_low_implications": (
            "Higher volatility means a wider realistic range of outcomes over a given period, in both "
            "directions — not just more downside. Lower volatility means price movement has been more "
            "gradual and predictable recently. Neither is inherently 'good' or 'bad' — it depends entirely "
            "on what someone is comfortable with and how long they intend to hold."
        ),
        "limitations": (
            "All of these are backward-looking statistical estimates from real historical price data, not "
            "predictions of a specific future move — volatility can change abruptly around news or events "
            "these models have no way to anticipate. GARCH/EGARCH need enough price history to fit properly "
            "and can occasionally fail to converge on a very short or unusual series."
        ),
    },
    {
        "key": "trend",
        "title": "Trend Analytics (Kalman Trend, Momentum, Regime Detection)",
        "what_it_does": (
            "Separates the underlying direction of a price from its day-to-day noise. The Kalman trend line "
            "smooths a noisy price series into a cleaner estimate of its current direction and speed. A "
            "separate machine-learning model (trained fresh on that instrument's own price history) estimates "
            "the probability the next period moves up vs. down — that's what StockNova calls 'momentum'. "
            "Regime detection classifies the current environment into one of six labels (risk-on, risk-off, "
            "momentum, mean-reversion, rate-shock, liquidity-crisis) based on recent volatility, trend, "
            "drawdown, and return-autocorrelation."
        ),
        "why_it_matters": (
            "Raw price charts are noisy — it's easy to mistake a short-term wiggle for a real change in "
            "direction. Trend and momentum tools exist to separate the two, and regime labels give a quick, "
            "plain-English summary of 'what kind of market is this behaving like right now', which is useful "
            "context for interpreting everything else on the page."
        ),
        "how_to_interpret": (
            "The Kalman trend line's slope (shown as 'current_trend') is a smoothed rate of change — positive "
            "means recently trending up, negative means trending down, and its magnitude reflects how fast. "
            "Momentum is shown as a probability (e.g. 62% chance of an up move) and phrased as 'Momentum "
            "strengthening' (≥58%), 'Momentum weakening' (≤42%), or 'Momentum neutral' in between. Regime "
            "labels appear as a badge (e.g. 'risk-on') summarizing volatility/trend/drawdown all at once."
        ),
        "high_low_implications": (
            "A steep positive trend or a high up-probability doesn't mean a move is guaranteed to continue — "
            "it summarizes recent statistical behavior, not a forecast with certainty. A 'risk-off' or "
            "'liquidity-crisis' regime label reflects that recent volatility/drawdown patterns resemble past "
            "stressed periods; a 'risk-on' label reflects the opposite pattern."
        ),
        "limitations": (
            "The regime classifier is a rule-based heuristic over recent statistics, not a fitted "
            "regime-switching model (StockNova also has a simplified two-state Markov-switching model "
            "alongside it, for comparison). The momentum model is trained fresh on each request from a "
            "limited window of price history — it's a real, backtested classifier, not a guarantee, and its "
            "own historical hit rate (shown on the Signal Intelligence page) is sometimes close to a coin "
            "flip, which StockNova reports honestly rather than hiding."
        ),
    },
    {
        "key": "optimizer",
        "title": "Portfolio Optimizer (Min-Variance, Max-Sharpe, Risk-Parity)",
        "what_it_does": (
            "Computes suggested position weights across a set of holdings using real historical price data. "
            "Min-variance finds the mix with the lowest overall predicted volatility. Max-Sharpe finds the mix "
            "with the best predicted return-per-unit-of-risk. Risk-parity spreads risk (not dollars) roughly "
            "evenly across holdings, so no single position dominates the portfolio's overall bumpiness. "
            "StockNova uses this math in two places: rebalancing an account's *existing* holdings (Portfolio "
            "Optimization page, which also offers factor-aware, regime-aware, and ML-enhanced variants), and "
            "building a *brand-new* portfolio from scratch (Model Portfolio Builder), which maps a stated risk "
            "tolerance directly onto one of these three objectives — low→min-variance, moderate→risk-parity, "
            "high→max-Sharpe."
        ),
        "why_it_matters": (
            "Deciding how much to put in each holding is itself a real quantitative problem — these three "
            "objectives represent three different, well-known ways of answering 'how should this be split up', "
            "each prioritizing something different (lowest bumpiness, best reward-for-risk, or balanced risk "
            "contribution)."
        ),
        "how_to_interpret": (
            "The output is a set of weights (percentages) that sum to 100% (minus any cash buffer). Alongside "
            "the weights, StockNova shows the resulting portfolio's expected return, expected volatility, and "
            "(where applicable) Sharpe ratio and expected drawdown — all computed from the same real "
            "historical data the weights were derived from, not separately assumed figures."
        ),
        "high_low_implications": (
            "A larger weight simply means the optimizer's chosen objective favored that holding more, given "
            "its own risk/return statistics and how it interacts with the others — a bigger allocation isn't "
            "an endorsement, just a mathematical output of the selected method."
        ),
        "limitations": (
            "Every objective here relies on historical returns/volatility/correlation as an input — real "
            "numbers, but backward-looking ones that may not hold in the future. Weight caps and other "
            "constraints are documented heuristics (e.g. the Model Portfolio Builder caps any single holding "
            "at 20-40% depending on risk tier), not fitted or universally 'correct' values."
        ),
    },
    {
        "key": "sector_filtering",
        "title": "Sector/Theme Filtering",
        "what_it_does": (
            "Lets a portfolio be screened to only include (or exclude) real, classified sectors — currently "
            "Technology, Financials, Industrials/Manufacturing, Consumer Staples/FMCG, and Smaller-Cap in "
            "StockNova's demo universe. This is the one preference dimension that's a genuine hard filter: "
            "an instrument with no real sector classification, or with too little real price history, is "
            "excluded rather than guessed about."
        ),
        "why_it_matters": (
            "Concentrating in, or avoiding, specific sectors is one of the most common and well-understood "
            "ways an investor expresses a preference or view, and it's something StockNova can enforce "
            "reliably because sector classification is real, persisted data, not an inference."
        ),
        "how_to_interpret": (
            "Preferred sectors narrow the eligible universe down to just those; avoided sectors are removed "
            "regardless of any preference. If a preferred sector matches nothing, StockNova says so explicitly "
            "and falls back to the full (minus avoided) universe rather than silently returning nothing."
        ),
        "high_low_implications": "Not applicable — this is a category filter, not a numeric signal.",
        "limitations": (
            "The universe is currently limited to instruments StockNova has both a real sector classification "
            "for and enough ingested price history on — a real instrument outside that set simply won't appear "
            "as a candidate, and won't be silently included with a guessed sector."
        ),
    },
    {
        "key": "model_portfolio",
        "title": "Model Portfolio Generation",
        "what_it_does": (
            "Builds a complete, brand-new model portfolio from a stated investor profile (investment amount, "
            "time horizon, risk tolerance, return expectations, sector preferences, company-size preference, "
            "dividend-vs-growth preference, liquidity tolerance) — screening a real universe, allocating with "
            "the optimizer described above, and computing real trend/volatility/regime/valuation signals for "
            "each selected holding. An AI layer then writes the plain-English explanation for each holding "
            "(why it fits, what its signals mean, why it got that weight) — but only ever describing facts "
            "that were actually computed; it's not permitted to invent one."
        ),
        "why_it_matters": (
            "This is StockNova's most complete, end-to-end feature: rather than reading several separate "
            "pages, a stated profile becomes one coherent, explained set of holdings in a single flow."
        ),
        "how_to_interpret": (
            "Each holding shows its weight and dollar allocation, real momentum/volatility/regime badges, a "
            "real market-cap bucket and dividend status, and a valuation label judged relative to that "
            "specific portfolio's own median P/E (not a fixed number) — plus three narrated sentences: why it "
            "fits the stated profile, what its signals mean in plain English, and why it received that weight."
        ),
        "high_low_implications": (
            "See the Volatility, Trend, and Signals/Hints sections above — each badge follows those same "
            "bands and phrasing."
        ),
        "limitations": (
            "Explicitly does not use valuation fundamentals beyond the relative P/E signal, dividend-yield "
            "beyond a simple payer/non-payer split, sentiment/news, or ethical/ESG data — see the Guidance "
            "Assistant's constraints section below for the full, current list, and why."
        ),
    },
    {
        "key": "signals_hints",
        "title": "Signals / Hints (Trend Strength, Momentum Shifts, Volatility Conditions)",
        "what_it_does": (
            "Turns raw computed numbers into short, safely-phrased plain-English labels, always describing a "
            "condition rather than recommending an action — for example 'Momentum strengthening', 'Momentum "
            "weakening', 'Volatility calm', 'Downside volatility elevated', 'Valuation appears reasonable'."
        ),
        "why_it_matters": (
            "A raw number like '0.62' or '0.24' means little without context — a short, consistent label "
            "makes the same underlying statistic quickly scannable across many holdings at once."
        ),
        "how_to_interpret": (
            "Each label is a direct, disclosed translation of a real number: momentum labels come from the "
            "model's up-probability, volatility labels from the calm/moderate/elevated/turbulent bands above, "
            "and valuation labels from a holding's P/E relative to its portfolio's own median. Hovering the "
            "underlying chart or badge shows the exact real figure behind the label."
        ),
        "high_low_implications": (
            "These labels intentionally describe a condition, never an instruction — 'Momentum weakening' "
            "means the model's recent up-probability has dropped, not that any particular action follows "
            "from that."
        ),
        "limitations": (
            "A label is only as fresh as the price history it was computed from, and — like every signal in "
            "this app — reflects statistical history, not a guarantee about what happens next."
        ),
    },
    {
        "key": "risk_scoring",
        "title": "Risk Scoring",
        "what_it_does": (
            "The Alerts & Health page computes a single 0-100 health score for a portfolio, starting at 100 "
            "and subtracting a real penalty for each triggered condition: a critical alert (e.g. drawdown "
            "beyond a threshold) subtracts 25, a warning (e.g. one position over a concentration threshold, a "
            "correlation spike between two holdings, factor exposure drifting from baseline) subtracts 10, and "
            "an informational note subtracts 2."
        ),
        "why_it_matters": (
            "A single number is a fast way to gauge overall portfolio health without reading every individual "
            "metric — though the underlying alerts list is always shown too, so the score is never a black box."
        ),
        "how_to_interpret": (
            "100 means no triggered conditions at all. Each triggered alert's own message explains exactly "
            "what tripped it and by how much (e.g. 'AAPL is 32% of the portfolio (threshold 25%)')."
        ),
        "high_low_implications": (
            "A lower score means more, or more severe, conditions are currently triggered — it's a summary of "
            "conditions being watched, not a forecast of what will happen to the portfolio's value."
        ),
        "limitations": (
            "The thresholds behind each check (25% concentration, -15% drawdown, 0.85 correlation, 15% factor "
            "drift) are configurable, disclosed defaults, not universal rules — and the score only reflects "
            "the specific conditions StockNova currently checks for, not every possible portfolio risk."
        ),
    },
    {
        "key": "regime_classification",
        "title": "Market Regime Classification",
        "what_it_does": (
            "Classifies recent price behavior for an instrument or portfolio into one of six labels — "
            "risk-on, risk-off, momentum, mean-reversion, rate-shock, or liquidity-crisis — based on recent "
            "volatility relative to its own longer-run average, recent cumulative return, drawdown, and "
            "return autocorrelation. A separate, simplified two-state (low-vol/high-vol) Markov-switching "
            "model runs alongside it for comparison."
        ),
        "why_it_matters": (
            "The same volatility or return number can mean different things depending on the broader "
            "environment — a regime label gives a quick, consistent summary of that context."
        ),
        "how_to_interpret": (
            "Risk-on: recent volatility is low relative to its own history and returns have been positive. "
            "Risk-off: the opposite — elevated relative volatility with negative returns. Momentum: returns "
            "show real positive autocorrelation (recent moves have been persisting). Mean-reversion: none of "
            "the more specific conditions apply. Rate-shock / liquidity-crisis: progressively more extreme "
            "combinations of elevated relative volatility and drawdown."
        ),
        "high_low_implications": (
            "A 'liquidity-crisis' or 'rate-shock' label reflects that recent statistics resemble historically "
            "stressed periods by this classifier's own rules — it is a description of recent, real price "
            "behavior, not a warning about what will happen next."
        ),
        "limitations": (
            "This is a deterministic, rule-based classifier over a handful of recent statistics — not a "
            "fitted, published regime model — and a short or unusual price window can produce a label that "
            "shifts quickly as new data comes in."
        ),
    },
    {
        "key": "fundamentals",
        "title": "Fundamentals (P/E, P/B, EPS, Dividend Yield, Market Cap)",
        "what_it_does": (
            "Shows a stock's real, current fundamentals on its detail page — trailing P/E, price-to-book, "
            "trailing EPS, dividend yield, and market cap — pulled live from Yahoo Finance via yfinance, the "
            "same data source used elsewhere in this app for market-cap bucketing and dividend classification."
        ),
        "why_it_matters": (
            "Price and volatility describe how a stock has moved; fundamentals describe what the underlying "
            "business actually looks like on paper — how expensive it is relative to earnings or book value, "
            "and whether it pays a dividend."
        ),
        "how_to_interpret": (
            "Each figure is shown as-is, with no scoring or labeling applied — a raw P/E of 38.6 means the "
            "stock trades at 38.6 times its trailing twelve-month earnings, not 'expensive' or 'cheap' in "
            "isolation. Any field showing '—' means Yahoo doesn't report that figure for this symbol; it's "
            "never guessed or estimated."
        ),
        "high_low_implications": (
            "No high/low band is applied here — unlike the model portfolio's relative valuation label, these "
            "are absolute numbers with no built-in interpretation."
        ),
        "limitations": (
            "This is a display-only feature: these absolute figures are not fed into the model portfolio's "
            "screening or allocation, which still only uses a portfolio-relative P/E signal and a simple "
            "dividend payer/non-payer split — see the Model Portfolio Generation section above."
        ),
    },
    {
        "key": "news",
        "title": "News Headlines",
        "what_it_does": (
            "Shows real, current news headlines for a stock on its detail page, and raises a real 'info' "
            "alert the first time a new headline appears for a symbol you actually hold — title, publisher, "
            "and a link to the real article, pulled live from Yahoo Finance."
        ),
        "why_it_matters": (
            "A price move often has a real, reportable cause — an earnings release, a guidance change, an "
            "executive departure. Surfacing the actual headline lets you go read the real source instead of "
            "guessing why something moved."
        ),
        "how_to_interpret": (
            "Each headline is shown exactly as its publisher wrote it — no rewriting, no summarization beyond "
            "whatever Yahoo itself includes, and no sentiment or impact score. An empty list means Yahoo has "
            "no recent headlines for that symbol right now, not that nothing happened."
        ),
        "high_low_implications": (
            "None — a headline is a fact that something was published, not a signal about whether it's "
            "good or bad news. Reading the actual article is how you find that out."
        ),
        "limitations": (
            "No sentiment or news-impact classification is applied anywhere in this app: Yahoo's free feed "
            "doesn't provide a sentiment score, and this app doesn't fabricate one. Headlines are not used as "
            "a screening filter or signal in the model portfolio or anywhere else — display and alerting only."
        ),
    },
    {
        "key": "tax",
        "title": "Tax: FIFO Lots and Wash-Sale Candidates",
        "what_it_does": (
            "Tracks every BUY as its own FIFO lot and, when a SELL closes one or more lots, records the "
            "realized gain/loss, holding period (short- vs. long-term), and — for a loss — whether a "
            "same-symbol BUY anywhere in the workspace within 30 calendar days before or after the sale (61 "
            "days total) makes it a wash-sale candidate. Available on the Tax page as a realized-gains table, "
            "a wash-candidates report, and a downloadable CSV — identically on Mini and Enterprise, since this "
            "reads the same trade ledger and official EOD prices every other screen does."
        ),
        "why_it_matters": (
            "A self-directed investor doing their own recordkeeping usually has to reconstruct FIFO cost basis "
            "and spot wash sales by hand from a spreadsheet. This surfaces both automatically from trades "
            "already entered, and flags the specific trap of replacing a taxable loss with a purchase in an "
            "IRA or 401(k), where the disallowed loss typically can't be recovered by adding to that account's "
            "basis (Pub 550 / Rev. Rul. 2008-5)."
        ),
        "how_to_interpret": (
            "Each account has a registration_type (taxable, traditional/Roth IRA, 401(k), other) set on the "
            "account form. A closed lot's 'Wash' column shows 'Candidate' plus an estimated disallowed-loss "
            "amount (the loss scaled by how much of the sold quantity was actually replaced) when a matching "
            "same-symbol buy exists in the window; it says '· IRA' when a replacement was in a "
            "IRA/401(k) account specifically."
        ),
        "high_low_implications": (
            "This has no 'high/low' reading — a lot either closes clean or gets flagged as a wash-sale "
            "candidate. An unflagged loss is simply a loss with no same-symbol replacement found in the "
            "window; it is not a guarantee the IRS would agree, just that this app's own scan found nothing."
        ),
        "limitations": (
            "Not tax software. Not investment advice. These are candidate flags for a CPA, not a "
            "determination under IRC Section 1091, and the CSV export is not a Form 1099-B — the broker's own "
            "tax documents always govern. Only FIFO is implemented (spec-lot selection is stored on the "
            "account but not yet used); wash-sale matching is same-symbol only, with no 'substantially "
            "identical security' logic across different tickers (e.g. two different companies in the same "
            "sector); and figures are computed in floating point, not fixed-point decimal, since this is an "
            "estimate tool, not a filing one."
        ),
    },
]


def get_module_guides() -> list[dict]:
    return MODULE_GUIDES


SYSTEM_CONSTRAINTS_SUMMARY = (
    "StockNova only screens by sector/theme as a real, hard filter. Allocations and signals are computed from "
    "real historical price data plus real volatility, momentum, trend, and regime statistics. The model "
    "portfolio's own screening/allocation does NOT use valuation metrics (P/E, fundamentals) beyond a simple "
    "portfolio-relative P/E signal, dividend yield beyond a simple payer/non-payer split, or "
    "market-capitalization tiers beyond a simple size bucket — sentiment analysis and ESG/ethical data remain "
    "entirely unsupported anywhere in the app, because no real data source for them was available when they "
    "were investigated (confirmed live, not assumed — see the backend README's model_portfolio design notes). "
    "Real news is different: raw headlines (no sentiment score) ARE viewable on a stock's detail page and "
    "raise a real alert for symbols you hold (see the News Headlines section above) — Yahoo just doesn't "
    "provide a sentiment score to go with them, so headlines are display/alerting only, never a screening "
    "filter or signal. Similarly, a stock's real absolute fundamentals — trailing P/E, price-to-book, "
    "trailing EPS, dividend yield, market cap — ARE viewable on that stock's detail page (see the "
    "Fundamentals section above); they're just not fed into the model portfolio's own decision-making. "
    "'Blue-chip vs. mid-cap' and 'dividend vs. growth' ARE real, enforceable screening filters via real "
    "market-cap and dividend-yield data; 'value vs. momentum' as a style filter, valuation beyond the "
    "relative-P/E signal, and any ESG/ethical/sentiment preference are NOT enforceable as filters. The "
    "'Smaller-Cap' sector bucket, where present, can serve as a rough, honest proxy for a small-company tilt."
)

DISCLAIMER = (
    "All insights provided are for educational and informational purposes only. "
    "They are not financial advice. Markets involve risk, and all investment decisions "
    "are solely the responsibility of the user. Please consult a qualified financial advisor "
    "before making investment decisions."
)
