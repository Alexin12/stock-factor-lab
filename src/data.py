"""Download, cache, clean, and audit daily price data from Yahoo Finance.

Think of this module as the ETL layer (like a SAS DATA step or SQL staging layer):
  1. Extract raw daily OHLCV + Adjusted Close via `yfinance`.
  2. Cache one parquet file per ticker in `data/raw/<TICKER>.parquet` so reruns
     never hit the Yahoo Finance API unless `--refresh` is explicitly requested.
  3. Clean and pivot into a single wide trading-day matrix (`Date x Ticker`) of
     Adjusted Close prices — without back-filling before an ETF's inception date.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd
import yfinance as yf

from src.config import (
    DEFAULT_CONFIG_PATH,
    get_all_required_tickers,
    get_universe_tickers,
    load_config,
    resolve_path,
)

RAW_COLUMNS = ["Open", "High", "Low", "Close", "Adj Close", "Volume"]


def _normalize_ticker_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Standardize a single ticker's OHLCV table before saving to parquet."""
    out = df.copy()
    # Normalize index to timezone-naive daily dates (YYYY-MM-DD)
    idx = pd.to_datetime(out.index)
    if getattr(idx, "tz", None) is not None:
        idx = idx.tz_localize(None)
    out.index = idx.normalize()
    out.index.name = "Date"

    # Keep standard columns that are present, in predictable order
    keep = [col for col in RAW_COLUMNS if col in out.columns]
    out = out[keep]

    # Sort chronologically, deduplicate dates, and drop rows with no Adjusted Close
    out = out.sort_index()
    out = out[~out.index.duplicated(keep="last")]
    if "Adj Close" in out.columns:
        out = out.dropna(subset=["Adj Close"])
    else:
        out = out.dropna(how="all")
    return out


def _extract_ticker_frame(downloaded: pd.DataFrame, ticker: str) -> pd.DataFrame:
    """Extract a flat OHLCV DataFrame for one ticker from a yfinance download."""
    if downloaded.empty:
        return pd.DataFrame(columns=RAW_COLUMNS)

    if isinstance(downloaded.columns, pd.MultiIndex):
        level0 = downloaded.columns.get_level_values(0)
        level1 = downloaded.columns.get_level_values(1)
        if ticker in level0:
            sub = downloaded[ticker]
        elif ticker in level1:
            sub = downloaded.xs(ticker, axis=1, level=1)
        else:
            return pd.DataFrame(columns=RAW_COLUMNS)
    else:
        sub = downloaded

    return _normalize_ticker_frame(sub)


def download_and_cache_tickers(
    tickers: Iterable[str],
    raw_dir: Path,
    start: str,
    end: str | None = None,
    refresh: bool = False,
) -> dict[str, Path]:
    """Download daily prices for missing tickers (or all if refresh=True) to parquet.

    Returns a mapping `{ticker: parquet_path}`.
    """
    raw_dir.mkdir(parents=True, exist_ok=True)
    ticker_list = list(dict.fromkeys(tickers))

    cached_paths: dict[str, Path] = {}
    to_download: list[str] = []

    for ticker in ticker_list:
        path = raw_dir / f"{ticker}.parquet"
        cached_paths[ticker] = path
        if refresh or not path.exists():
            to_download.append(ticker)

    if not to_download:
        return cached_paths

    # auto_adjust=False preserves both raw Close and dividend/split-adjusted Adj Close.
    downloaded = yf.download(
        tickers=to_download,
        start=start,
        end=end,
        auto_adjust=False,
        group_by="ticker",
        progress=False,
        threads=True,
    )

    missing_after_download: list[str] = []
    for ticker in to_download:
        frame = _extract_ticker_frame(downloaded, ticker)
        if frame.empty:
            missing_after_download.append(ticker)
            continue
        frame.to_parquet(cached_paths[ticker], engine="pyarrow")

    if missing_after_download:
        raise RuntimeError(
            f"Failed to download price data for tickers: {missing_after_download}"
        )

    return cached_paths


def load_raw_ticker(ticker: str, raw_dir: Path) -> pd.DataFrame:
    """Load a single ticker's cached raw parquet file."""
    path = raw_dir / f"{ticker}.parquet"
    if not path.exists():
        raise FileNotFoundError(
            f"Cached parquet not found for {ticker}: {path}. Run `python -m src.data` first."
        )
    df = pd.read_parquet(path, engine="pyarrow")
    df.index = pd.to_datetime(df.index).normalize()
    df.index.name = "Date"
    return df.sort_index()


def clean_adj_close(
    raw_frames: dict[str, pd.DataFrame],
    max_ffill_days: int = 3,
) -> pd.DataFrame:
    """Combine per-ticker raw DataFrames into a clean wide Adjusted Close matrix.

    Cleaning rules (designed to avoid fabricating history or leaking future data):
      1. Outer-join all tickers on trading dates and sort chronologically.
      2. Replace non-positive prices (<= 0) with NaN so bad prints cannot break returns.
      3. Forward-fill tiny interior gaps up to `max_ffill_days` *only* after each
         ticker's first valid price (pandas `ffill` naturally leaves pre-inception
         values as NaN — we never back-fill).
      4. Drop any dates where every single ticker is NaN.
    """
    series_map: dict[str, pd.Series] = {}
    for ticker, df in raw_frames.items():
        if "Adj Close" not in df.columns:
            raise ValueError(f"Ticker {ticker} is missing 'Adj Close' column.")
        s = df["Adj Close"].astype(float)
        s = s.where(s > 0.0, np.nan)
        series_map[ticker] = s

    prices = pd.DataFrame(series_map).sort_index()
    prices.index = pd.to_datetime(prices.index).normalize()
    prices.index.name = "Date"

    if max_ffill_days > 0:
        # Forward-fill small interior gaps (e.g. a single missing Yahoo quote),
        # while strictly keeping pre-inception dates as NaN.
        prices = prices.ffill(limit=max_ffill_days)

    prices = prices.dropna(how="all")
    return prices


def load_adj_close(
    tickers: Iterable[str],
    raw_dir: Path,
    max_ffill_days: int = 3,
) -> pd.DataFrame:
    """Load cached raw parquet files and return the cleaned wide Adj Close table."""
    raw_frames = {ticker: load_raw_ticker(ticker, raw_dir) for ticker in tickers}
    return clean_adj_close(raw_frames, max_ffill_days=max_ffill_days)


def build_data_audit(
    prices: pd.DataFrame,
    raw_frames: dict[str, pd.DataFrame],
    ticker_descriptions: dict[str, str] | None = None,
    in_sample_start: str = "2005-01-01",
) -> pd.DataFrame:
    """Summarize data coverage and quality per ticker (no return/performance peeking).

    Think of this like running `PROC CONTENTS` + `PROC MEANS` in SAS or a QA query
    in SQL before touching any modeling.
    """
    in_sample_dt = pd.Timestamp(in_sample_start)
    rows: list[dict[str, object]] = []

    for ticker in prices.columns:
        col = prices[ticker]
        valid = col.dropna()
        first_date = valid.index.min()
        last_date = valid.index.max()

        # Count interior NaNs *after* the ETF's first trading day in the raw series
        raw_col = raw_frames[ticker]["Adj Close"]
        aligned_raw = raw_col.reindex(prices.index)
        active_slice = aligned_raw.loc[first_date:last_date]
        interior_missing_raw = int(active_slice.isna().sum())
        interior_missing_clean = int(col.loc[first_date:last_date].isna().sum())

        # Full 12-month warmup available before 2005-01-01? (<= 2004-01-05)
        warmup_ready_2005 = bool(first_date <= (in_sample_dt - pd.DateOffset(months=12) + pd.Timedelta(days=5)))

        rows.append(
            {
                "ticker": ticker,
                "category": (ticker_descriptions or {}).get(ticker, "Benchmark"),
                "first_date": first_date.strftime("%Y-%m-%d"),
                "last_date": last_date.strftime("%Y-%m-%d"),
                "trading_days": int(valid.shape[0]),
                "raw_interior_gaps": interior_missing_raw,
                "clean_interior_gaps": interior_missing_clean,
                "ready_for_2005_start": warmup_ready_2005,
            }
        )

    return pd.DataFrame(rows)


def sync_universe_data(
    config_path: str | Path = DEFAULT_CONFIG_PATH,
    refresh: bool = False,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """End-to-end data sync: download missing tickers, clean, save processed matrix, audit."""
    cfg = load_config(config_path)
    raw_dir = resolve_path(cfg, "raw_data_dir")
    processed_dir = resolve_path(cfg, "processed_data_dir")
    processed_dir.mkdir(parents=True, exist_ok=True)

    universe_name = cfg["universe"]["active"]
    all_tickers = get_all_required_tickers(cfg, universe_name=universe_name)
    descriptions = dict(cfg["universe"][universe_name]["tickers"])
    benchmark = cfg["universe"]["benchmark"]
    descriptions.setdefault(benchmark, "Benchmark - S&P 500")

    download_and_cache_tickers(
        tickers=all_tickers,
        raw_dir=raw_dir,
        start=cfg["data"]["download_start"],
        end=cfg["data"]["download_end"],
        refresh=refresh,
    )

    raw_frames = {t: load_raw_ticker(t, raw_dir) for t in all_tickers}
    prices = clean_adj_close(
        raw_frames,
        max_ffill_days=int(cfg["data"]["max_ffill_days"]),
    )

    processed_path = processed_dir / f"{universe_name}_adj_close.parquet"
    prices.to_parquet(processed_path, engine="pyarrow")

    audit = build_data_audit(
        prices=prices,
        raw_frames=raw_frames,
        ticker_descriptions=descriptions,
        in_sample_start=cfg["splits"]["in_sample"]["start"],
    )
    return prices, audit


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Download, cache, and audit ETF daily Adjusted Close prices."
    )
    parser.add_argument(
        "--config",
        default=str(DEFAULT_CONFIG_PATH),
        help="Path to config.yaml",
    )
    parser.add_argument(
        "--refresh",
        action="store_true",
        help="Re-download all tickers from Yahoo Finance even if cached parquet exists.",
    )
    args = parser.parse_args()

    cfg = load_config(args.config)
    universe_name = cfg["universe"]["active"]
    universe_tickers = get_universe_tickers(cfg, universe_name=universe_name)

    prices, audit = sync_universe_data(config_path=args.config, refresh=args.refresh)

    print(f"\nUniverse: {universe_name} ({len(universe_tickers)} ETFs + benchmark {cfg['universe']['benchmark']})")
    print(f"Clean Adj Close shape: {prices.shape[0]} trading days x {prices.shape[1]} tickers")
    print(f"Overall date span: {prices.index.min().strftime('%Y-%m-%d')} to {prices.index.max().strftime('%Y-%m-%d')}\n")
    print(audit.to_string(index=False))


if __name__ == "__main__":
    main()
