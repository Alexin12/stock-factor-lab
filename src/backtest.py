"""Portfolio construction, rebalancing, transaction costs, and return calculation.

Planned Step 1 implementation (pending plan approval):
- Monthly rebalance on the last trading day of each month.
- Signals observed at month-end close `t` determine portfolio weights held from
  trading day `t+1` through the next month-end `t_next` (strictly no same-day look-ahead).
- Long-only top third (equal weight) and long-short (top third minus bottom third).
- Transaction costs charged on actual weight turnover (including portfolio drift
  between rebalances) at 10 bps/side for ETFs and 20 bps/side for stocks.
- Benchmarks: buy-and-hold SPY and monthly equal-weight universe portfolio.
"""

from __future__ import annotations
