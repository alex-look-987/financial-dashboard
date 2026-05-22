from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import pandas as pd


@dataclass(frozen=True)
class Timeframe:
    """Dashboard timeframe metadata shared by IBAPI, aggregation, and Plotly."""

    name: str
    label: str
    ib_bar_size: str
    ib_duration: str


DEFAULT_TIMEFRAMES: tuple[Timeframe, ...] = (
    Timeframe("1min", "1 min", "1 min", "2 D"),
    Timeframe("15mins", "15 mins", "15 mins", "2 W"),
    Timeframe("1hour", "1 hour", "1 hour", "1 M"),
    Timeframe("4hours", "4 hours", "4 hours", "3 M"),
    Timeframe("1day", "1 day", "1 day", "4 M"),
    Timeframe("1week", "1 week", "1 week", "2 Y"),
    Timeframe("1month", "1 month", "1 month", "5 Y"),
)

TIMEFRAME_BY_NAME = {timeframe.name: timeframe for timeframe in DEFAULT_TIMEFRAMES}


def timeframe_names(timeframes: Iterable[Timeframe] = DEFAULT_TIMEFRAMES) -> list[str]:
    return [timeframe.name for timeframe in timeframes]


def floor_timestamp(timestamp, timeframe: Timeframe | str) -> pd.Timestamp:
    """Return the opening timestamp for the bar containing ``timestamp``."""

    tf = TIMEFRAME_BY_NAME[timeframe] if isinstance(timeframe, str) else timeframe
    ts = pd.Timestamp(timestamp)

    if tf.name == "1min":
        return ts.floor("min")
    if tf.name == "15mins":
        return ts.floor("15min")
    if tf.name == "1hour":
        return ts.floor("h")
    if tf.name == "4hours":
        return ts.floor("4h")
    if tf.name == "1day":
        return ts.normalize()
    if tf.name == "1week":
        return (ts - pd.Timedelta(days=ts.weekday())).normalize()
    if tf.name == "1month":
        return pd.Timestamp(year=ts.year, month=ts.month, day=1, tz=ts.tz)

    raise ValueError(f"Unsupported timeframe: {tf.name}")
