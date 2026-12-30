# Experiment Log (`RESULTS.md`)

This file is the permanent, append-only record of every experiment run in `stock-factor-lab` — **including failed ideas and negative results**.

## Research Protocol

- **In-sample (development):** `2005-01-01` – `2018-12-31`
- **Validation:** `2019-01-01` – `2021-12-31`
- **Holdout (LOCKED):** `2022-01-01` – present *(Status: **UNOPENED** — do not evaluate until explicitly instructed `"run holdout"`)*
- **Tuning Budget:** Maximum ~10 parameter variants per factor.

---

## Tuning Budget Tracker

| Factor | Universe | Variants Tried | Budget Cap | Holdout Run? |
| --- | --- | ---: | ---: | --- |
| Momentum (12-1) | `etf_v1` | 0 | 10 | No (locked) |

---

## Step 0: Data Setup & Audit

- **Date:** 2026-12-30
- **Action:** Initialized repository and downloaded `etf_v1` (30 ETFs + `SPY` benchmark) via `yfinance` (`auto_adjust=False`, preserving raw OHLCV + `Adj Close`).
- **Coverage:** `2003-11-03` to `2026-12-29` (`5,825` trading days, `31` cached parquet files in `data/raw/`).
- **Data quality:** `0` interior missing trading days across all 31 tickers.
- **Staggered inceptions (handled without back-filling):**
  - `25` of `30` universe ETFs (+ `SPY`) have full 12-month history before `2005-01-01`.
  - `GLD` (`2004-11-18`), `DBC` (`2006-02-06`), `USO` (`2006-04-10`), `SLV` (`2006-04-28`), and `HYG` (`2007-04-11`) enter the eligible universe automatically once each has a complete 12-month lookback window.
- **Backtests run:** None (awaiting Step 1 plan approval).

---

## Step 1: Momentum (12-1)

*Pending plan approval. No backtests have been run yet.*
