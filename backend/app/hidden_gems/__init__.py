"""Hidden Gems Lab: a weekly discovery scan of US-listed common stocks (NYSE,
Nasdaq, NYSE American) above a size/liquidity floor, scored on eight
cross-sectional factors into a 0-100 Hidden Gem Score.

Deterministic scoring on fetched market data; the only model-generated inputs
are LLM-scored headline sentiment and headline event flags, labeled as such.
Analytical discovery signals only — not investment advice, and the labels
have not been validated by a backtest.
"""
