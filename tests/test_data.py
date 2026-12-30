"""Unit tests for config loading, data cleaning, and parquet caching."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from src.config import get_all_required_tickers, get_universe_tickers, load_config
from src.data import clean_adj_close, download_and_cache_tickers, load_adj_close


def test_config_splits_are_strictly_ordered_and_disjoint() -> None:
    cfg = load_config()
    in_start = pd.Timestamp(cfg["splits"]["in_sample"]["start"])
    in_end = pd.Timestamp(cfg["splits"]["in_sample"]["end"])
    val_start = pd.Timestamp(cfg["splits"]["validation"]["start"])
    val_end = pd.Timestamp(cfg["splits"]["validation"]["end"])
    hold_start = pd.Timestamp(cfg["splits"]["holdout"]["start"])

    assert in_start < in_end < val_start < val_end < hold_start
    assert pd.Timestamp(cfg["data"]["download_start"]) <= in_start - pd.DateOffset(months=12)


def test_config_universe_v1_has_30_unique_etfs_plus_spy() -> None:
    cfg = load_config()
    tickers = get_universe_tickers(cfg, "etf_v1")
    all_tickers = get_all_required_tickers(cfg, "etf_v1")

    assert len(tickers) == 30
    assert len(set(tickers)) == 30
    assert cfg["universe"]["benchmark"] == "SPY"
    assert "SPY" not in tickers
    assert len(all_tickers) == 31


def test_clean_adj_close_never_backfills_before_inception() -> None:
    dates_old = pd.bdate_range("2020-01-01", periods=10)
    dates_new = dates_old[5:]  # Launches halfway through

    raw_frames = {
        "OLD": pd.DataFrame({"Adj Close": np.linspace(100.0, 109.0, len(dates_old))}, index=dates_old),
        "NEW": pd.DataFrame({"Adj Close": np.linspace(50.0, 54.0, len(dates_new))}, index=dates_new),
    }

    cleaned = clean_adj_close(raw_frames, max_ffill_days=3)

    # Pre-inception rows for NEW must stay NaN (no back-filling)
    assert cleaned.loc[dates_old[:5], "NEW"].isna().all()
    assert cleaned.loc[dates_new, "NEW"].notna().all()


def test_clean_adj_close_ffills_short_interior_gap_only_and_rejects_non_positive() -> None:
    dates = pd.bdate_range("2020-01-01", periods=10)
    # Interior 2-day gap (should ffill when limit=3) + a non-positive print + 4-day gap at end
    vals = [100.0, np.nan, np.nan, 103.0, -5.0, 105.0, np.nan, np.nan, np.nan, np.nan]
    raw_frames = {"AAA": pd.DataFrame({"Adj Close": vals}, index=dates)}

    cleaned = clean_adj_close(raw_frames, max_ffill_days=2)

    # 2-day gap gets filled with 100.0
    assert cleaned.loc[dates[1], "AAA"] == 100.0
    assert cleaned.loc[dates[2], "AAA"] == 100.0
    # Non-positive -5.0 becomes NaN then ffilled from 103.0
    assert cleaned.loc[dates[4], "AAA"] == 103.0
    # 4-day gap only fills first 2 days, leaving days 8 and 9 as NaN (and dropped by dropna(how='all'))
    assert len(cleaned) == 8
    assert cleaned.loc[dates[6], "AAA"] == 105.0
    assert cleaned.loc[dates[7], "AAA"] == 105.0


def test_download_uses_parquet_cache_without_hitting_yfinance(tmp_path: Path) -> None:
    dates = pd.bdate_range("2020-01-01", periods=5)
    sample = pd.DataFrame(
        {
            "Open": [10.0] * 5,
            "High": [11.0] * 5,
            "Low": [9.0] * 5,
            "Close": [10.5] * 5,
            "Adj Close": [10.0, 10.2, 10.4, 10.3, 10.6],
            "Volume": [1000] * 5,
        },
        index=dates,
    )
    sample.index.name = "Date"
    sample.to_parquet(tmp_path / "SPY.parquet", engine="pyarrow")

    with patch("src.data.yf.download") as mock_download:
        paths = download_and_cache_tickers(
            tickers=["SPY"],
            raw_dir=tmp_path,
            start="2020-01-01",
            refresh=False,
        )
        mock_download.assert_not_called()

    assert paths["SPY"].exists()
    prices = load_adj_close(["SPY"], raw_dir=tmp_path)
    assert list(prices.columns) == ["SPY"]
    assert len(prices) == 5
