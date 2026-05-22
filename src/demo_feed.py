from __future__ import annotations

import threading
import time

import numpy as np
import pandas as pd

from src.market_store import MarketStore, Tick


class DemoTickFeed:
    """Small random-walk tick source used when TWS is not connected."""

    def __init__(self, store: MarketStore, symbol: str, interval_seconds: float = 0.5):
        self.store = store
        self.symbol = symbol.upper()
        self.interval_seconds = interval_seconds
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._rng = np.random.default_rng()

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name=f"demo-feed-{self.symbol}", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)

    def _run(self) -> None:
        price = self.store.latest_close(self.symbol) or 1.0
        timestamp = self.store.latest_date(self.symbol) or pd.Timestamp.utcnow().tz_localize(None)

        while not self._stop.is_set():
            timestamp = pd.Timestamp(timestamp) + pd.Timedelta(seconds=1)
            price = max(0.00001, price + float(self._rng.normal(0, 0.00004)))
            self.store.apply_tick(
                Tick(
                    symbol=self.symbol,
                    timestamp=pd.Timestamp(timestamp),
                    price=price,
                    source="demo",
                )
            )
            time.sleep(self.interval_seconds)
