"""Stock Signals Lab: ranks the S&P 500 on a deterministic multi-factor score
(financial strength 30%, trend 25%, sector momentum 20%, news sentiment 25%)
and labels next-day/week/month direction as Likely Up / Neutral / Likely Down.

Enterprise Lab only (gated on `features.labs` in the backend, not just the
nav). Analytical signals, not investment advice, and not validated by a
backtest. Every input is real fetched data except headline sentiment, which is
scored by an LLM and labeled as such wherever it is shown. Anything missing
falls back to a neutral score and is recorded in that row's `assumptions`.
"""
