"""FIFO lot cost-basis tracking and wash-sale *candidate* detection, layered
on top of the existing trade ledger for US self-directed accounts.

Not tax software. Not investment advice. Every figure this package produces
(realized gain/loss, wash-sale flags, IRA-trap warnings) is a candidate for
the account holder's CPA, not a determination under IRC §1091 and not a Form
1099-B — the broker's own tax documents always govern. See `app.tax.router`
for the disclaimer copy every API response and CSV export carries.

Deliberately a parallel, additive ledger: `Position.avg_cost` (see
`app.portfolio.crud`) keeps powering the existing dashboard/holdings math
completely unchanged. Nothing here is read by any pre-existing endpoint.
"""
