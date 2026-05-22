from __future__ import annotations

from collections import OrderedDict
from dataclasses import asdict, dataclass
from threading import RLock
from typing import Any

import pandas as pd

from src.timeframes import DEFAULT_TIMEFRAMES, Timeframe, floor_timestamp


@dataclass(frozen=True)
class Tick:
    """Normalized market-data tick consumed by the OHLC aggregators."""

    symbol: str
    timestamp: pd.Timestamp
    price: float
    size: float = 0.0
    source: str = "unknown"


@dataclass
class OhlcBar:
    """Mutable OHLC bar updated by every tick in its timeframe bucket."""

    date: pd.Timestamp
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0
    ticks: int = 0

    def apply_tick(self, price: float, size: float = 0.0) -> None:
        self.high = max(self.high, price)
        self.low = min(self.low, price)
        self.close = price
        self.volume += size
        self.ticks += 1


@dataclass
class StreamStatus:
    source: str = "idle"
    connected: bool = False
    message: str = "waiting"
    last_tick_at: str | None = None
    last_price: float | None = None
    tick_count: int = 0


class OhlcAggregator:
    """Aggregates normalized ticks into one OHLC series for a timeframe."""

    def __init__(self, timeframe: Timeframe, max_bars: int = 5000):
        self.timeframe = timeframe
        self.max_bars = max_bars
        self._bars: OrderedDict[pd.Timestamp, OhlcBar] = OrderedDict()

    def seed(self, df: pd.DataFrame) -> None:
        """Bootstrap the series with historical bars."""

        if df.empty:
            return

        required = {"date", "open", "high", "low", "close"}
        missing = required.difference(df.columns)
        if missing:
            raise ValueError(f"Missing OHLC columns: {', '.join(sorted(missing))}")

        clean = df.copy()
        clean["date"] = pd.to_datetime(clean["date"], errors="coerce")
        clean = clean.dropna(subset=["date"]).sort_values("date")

        for row in clean.itertuples(index=False):
            bar = OhlcBar(
                date=pd.Timestamp(row.date),
                open=round(float(row.open), 5),
                high=round(float(row.high), 5),
                low=round(float(row.low), 5),
                close=round(float(row.close), 5),
                volume=float(getattr(row, "volume", 0.0) or 0.0),
                ticks=int(getattr(row, "ticks", 0) or 0),
            )
            self._bars[bar.date] = bar

        self._prune()

    def apply_tick(self, tick: Tick) -> OhlcBar:
        bucket = floor_timestamp(tick.timestamp, self.timeframe)
        price = round(float(tick.price), 5)

        if bucket not in self._bars:
            self._bars[bucket] = OhlcBar(
                date=bucket,
                open=price,
                high=price,
                low=price,
                close=price,
                volume=float(tick.size or 0.0),
                ticks=1,
            )
            self._bars.move_to_end(bucket)
            self._prune()
            return self._bars[bucket]

        bar = self._bars[bucket]
        bar.apply_tick(price, float(tick.size or 0.0))
        self._bars.move_to_end(bucket)
        return bar

    def snapshot(self) -> pd.DataFrame:
        rows = [asdict(bar) for bar in self._bars.values()]
        if not rows:
            return pd.DataFrame(columns=["date", "open", "high", "low", "close", "volume", "ticks"])
        return pd.DataFrame(rows).sort_values("date").reset_index(drop=True)

    def latest_close(self) -> float | None:
        if not self._bars:
            return None
        return next(reversed(self._bars.values())).close

    def latest_date(self) -> pd.Timestamp | None:
        if not self._bars:
            return None
        return next(reversed(self._bars.values())).date

    def _prune(self) -> None:
        while len(self._bars) > self.max_bars:
            self._bars.popitem(last=False)


class MarketStore:
    """Thread-safe in-memory market state read by Dash callbacks."""

    def __init__(self, timeframes: tuple[Timeframe, ...] = DEFAULT_TIMEFRAMES, max_bars: int = 5000):
        self.timeframes = timeframes
        self.max_bars = max_bars
        self._lock = RLock()
        self._series: dict[str, dict[str, OhlcAggregator]] = {}
        self._status: dict[str, StreamStatus] = {}

    def ensure_symbol(self, symbol: str) -> None:
        normalized = symbol.upper()
        if normalized in self._series:
            return
        self._series[normalized] = {
            timeframe.name: OhlcAggregator(timeframe, max_bars=self.max_bars)
            for timeframe in self.timeframes
        }
        self._status[normalized] = StreamStatus()

    def seed_bars(self, symbol: str, timeframe_name: str, df: pd.DataFrame) -> None:
        with self._lock:
            normalized = symbol.upper()
            self.ensure_symbol(normalized)
            self._series[normalized][timeframe_name].seed(df)
            self._status[normalized].message = "historical bars loaded"

    def apply_tick(self, tick: Tick) -> None:
        with self._lock:
            normalized = tick.symbol.upper()
            self.ensure_symbol(normalized)

            for aggregator in self._series[normalized].values():
                aggregator.apply_tick(tick)

            status = self._status[normalized]
            status.source = tick.source
            status.connected = True
            status.message = "streaming"
            status.last_tick_at = pd.Timestamp(tick.timestamp).isoformat()
            status.last_price = round(float(tick.price), 5)
            status.tick_count += 1

    def set_status(self, symbol: str, **updates: Any) -> None:
        with self._lock:
            normalized = symbol.upper()
            self.ensure_symbol(normalized)
            status = self._status[normalized]
            for key, value in updates.items():
                if hasattr(status, key):
                    setattr(status, key, value)

    def snapshot(self, symbol: str) -> dict[str, Any]:
        with self._lock:
            normalized = symbol.upper()
            self.ensure_symbol(normalized)
            return {
                "symbol": normalized,
                "status": asdict(self._status[normalized]),
                "bars": {
                    name: aggregator.snapshot()
                    for name, aggregator in self._series[normalized].items()
                },
            }

    def latest_close(self, symbol: str, timeframe_name: str = "1min") -> float | None:
        with self._lock:
            normalized = symbol.upper()
            self.ensure_symbol(normalized)
            return self._series[normalized][timeframe_name].latest_close()

    def latest_date(self, symbol: str, timeframe_name: str = "1min") -> pd.Timestamp | None:
        with self._lock:
            normalized = symbol.upper()
            self.ensure_symbol(normalized)
            return self._series[normalized][timeframe_name].latest_date()
