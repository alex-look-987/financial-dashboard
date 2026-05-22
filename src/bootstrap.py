from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.market_store import MarketStore
from src.timeframes import DEFAULT_TIMEFRAMES


def load_csv_bootstrap(store: MarketStore, symbol: str, root: Path) -> list[Path]:
    """Load local CSV files once as demo/bootstrap data, never as live transport."""

    loaded: list[Path] = []
    normalized = symbol.lower()

    for timeframe in DEFAULT_TIMEFRAMES:
        path = root / f"{normalized}_{timeframe.name}.csv"
        if not path.exists():
            continue
        df = pd.read_csv(path)
        store.seed_bars(symbol, timeframe.name, df)
        loaded.append(path)

    if loaded:
        store.set_status(
            symbol,
            source="demo",
            connected=True,
            message=f"bootstrapped {len(loaded)} CSV files",
        )

    return loaded
