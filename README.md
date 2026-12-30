# stock-factor-lab

A small, honest research lab testing whether classic equity factors — starting with **12-1 momentum**, and later **low-volatility**, **value**, and **quality** — still produce excess returns after realistic transaction costs, especially in recent years.

> **This is a learning and research project, not a trading system.** It does not try to predict tomorrow's price.

---

## Core Rules (How We Avoid Fooling Ourselves)

1. **Strict time splits** (defined in [`config.yaml`](config.yaml)):
   - **In-sample (development):** `2005-01-01` to `2018-12-31`
   - **Validation:** `2019-01-01` to `2021-12-31`
   - **Holdout (locked):** `2022-01-01` to today — **never touched** until explicitly unlocked once at the end.
2. **Walk-forward testing:** Rolling train/test windows with per-period reporting.
3. **Tuning budget:** Every parameter variant tried is logged in [`RESULTS.md`](RESULTS.md) (failures included), capped at ~10 variants per factor.
4. **Look-ahead bias tests:** Automated `pytest` checks verify that shifting future prices cannot change a signal computed on date `t`.
5. **Honest baselines & costs:** Every result is shown alongside buy-and-hold `SPY` and an equal-weight universe portfolio, both **gross (before costs)** and **net (after costs: 10 bps/side for ETFs, 20 bps/side for stocks)**.
6. **Simplicity first:** If a result looks too good to be true, assume a bug and investigate.

---

## Repository Structure

```text
stock-factor-lab/
├── config.yaml         # Dates, universe definitions, costs, and factor parameters
├── RESULTS.md          # Running log of every experiment, parameters, and outcomes
├── Makefile            # One-command workflows
├── src/
│   ├── config.py       # Loads and validates config.yaml
│   ├── data.py         # Downloads from yfinance, caches to data/raw/*.parquet, cleans prices
│   ├── factors.py      # Factor signal computations (no look-ahead)
│   ├── backtest.py     # Portfolio construction, rebalancing, transaction costs, returns
│   └── metrics.py      # CAGR, volatility, Sharpe, max drawdown, turnover, hit rate
├── tests/              # Unit tests, including strict look-ahead bias tests
├── notebooks/          # Exploration only; all production logic lives in src/
├── data/
│   ├── raw/            # Cached parquet downloads (gitignored; regenerated locally)
│   └── processed/      # Cleaned aligned price matrices (gitignored)
└── reports/            # Saved charts and tables
```

---

## Quick Start (One Command)

Requires Python 3.11+ (with `uv` or standard `pip`).

```bash
# 1. Create virtual environment and install dependencies
make setup

# 2. Download and cache the ETF universe to data/raw/ as parquet
make data

# 3. Run all unit tests
make test
```

Without `make`:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m src.data
pytest -v
```

*(A single `make step1` command to run the full Step 1 Momentum pipeline and save charts to `reports/` will be added once the Step 1 backtest plan is approved.)*

---

## Data & Known Biases

- **Universe v1 (`etf_v1`)**: 30 liquid ETFs across US sectors (10), international equities (10), bonds (6), and commodities (4), plus `SPY` as benchmark.
  - *Note on ETF survivorship/popularity bias:* Picking 30 liquid ETFs that exist today introduces mild hindsight bias compared to selecting ETFs in 2005, and 5 ETFs (`GLD`, `DBC`, `SLV`, `USO`, `HYG`) launched between late 2004 and 2007. We handle staggered inceptions honestly: an ETF only becomes eligible once it has a full lookback window of real trading history — never back-filled.
- **Universe v2 (later):** Current S&P 500 constituents (survivorship bias will be explicitly measured and documented).
- **Adjusted Close:** All prices use Yahoo Finance `Adj Close` (which adjusts for stock splits and reinvested dividends/distributions), so total return is measured rather than price-only return.
