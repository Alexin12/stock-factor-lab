"""Load and validate project configuration from config.yaml."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config.yaml"


def load_config(config_path: str | Path = DEFAULT_CONFIG_PATH) -> dict[str, Any]:
    """Read config.yaml into a plain Python dictionary.

    Parameters
    ----------
    config_path:
        Path to the YAML config file. Defaults to `<repo_root>/config.yaml`.
    """
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")
    with path.open("r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    if not isinstance(cfg, dict):
        raise ValueError(f"Expected mapping at top level of {path}")
    return cfg


def get_universe_tickers(cfg: dict[str, Any], universe_name: str | None = None) -> list[str]:
    """Return the ordered list of tradeable tickers for the selected universe."""
    name = universe_name or cfg["universe"]["active"]
    tickers_map = cfg["universe"][name]["tickers"]
    return list(tickers_map.keys())


def get_all_required_tickers(cfg: dict[str, Any], universe_name: str | None = None) -> list[str]:
    """Return universe tickers plus the benchmark ticker (deduplicated, order preserved)."""
    tickers = get_universe_tickers(cfg, universe_name=universe_name)
    benchmark = cfg["universe"]["benchmark"]
    if benchmark not in tickers:
        tickers.append(benchmark)
    return tickers


def resolve_path(cfg: dict[str, Any], key: str, base_dir: Path = PROJECT_ROOT) -> Path:
    """Resolve a configured relative path under `paths:` to an absolute Path."""
    rel = Path(cfg["paths"][key])
    return rel if rel.is_absolute() else base_dir / rel
