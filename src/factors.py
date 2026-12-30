"""Factor signal computations.

Every signal function in this module MUST be strictly causal:
the signal value at date `t` may only depend on data available on or before `t`.
This invariant is verified by automated look-ahead bias tests in `tests/`.

Planned Step 1 implementation (pending plan approval):
- `compute_momentum_12_1(prices, rebalance_dates, lookback_months=12, skip_months=1)`
"""

from __future__ import annotations

import pandas as pd


def compute_momentum_12_1(
    prices: pd.DataFrame,
    lookback_months: int = 12,
    skip_months: int = 1,
) -> pd.DataFrame:
    """Compute 12-1 momentum signal at each month-end rebalance date.

    To be implemented in Step 1 once the research plan is approved.
    """
    raise NotImplementedError("Step 1 momentum signal will be implemented after plan approval.")
