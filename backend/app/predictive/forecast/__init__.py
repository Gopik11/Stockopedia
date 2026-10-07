"""Point-in-time, walk-forward research scores for the existing /predict stack.

Horizons of 5, 21 and 63 trading days; the target is excess return versus
SPY. Every model is compared out of sample against two baselines (always
flat; sign of 12-1 momentum), and a baseline ships instead whenever the model
doesn't beat it. Scores are research output — never Buy/Sell — and never feed
lots, tax, P&L or the optimizer.
"""
