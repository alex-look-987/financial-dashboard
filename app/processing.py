import numpy as np
import pandas as pd
from typing import Tuple
from ta.momentum import rsi
from ta.volatility import AverageTrueRange
from src.technical_indicators import ma_computation

TARGET = 'mean'
FEATURE, WINDOW = ['close'], [3, 5, 8]

ATR_WINDOW = 5
RSI_TARGET = 'high'
RSI_WINDOW, RSI_MA_WINDOW = 5, 5

sub_indicators = ['rsi', 'atr']


def data_processor(df: pd.DataFrame, over_ti: str, sub_ti: list[str]) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Prepare candle colors and split overlay/subpanel indicator data."""

    df['date'] = pd.to_datetime(df['date'])
    df['color'] = np.where(df['open'] < df['close'], 'orange', 'white')
    df['bar_index'] = np.arange(len(df), dtype='int32')
    df['date_label'] = df['date'].dt.strftime('%Y-%m-%d %H:%M:%S')

    over_cols = [col for col in df.columns if over_ti in col]
    sub_cols = [col for col in df.columns if any(k in col for k in sub_ti)]

    for required in ('date', 'bar_index', 'date_label'):
        if required not in sub_cols:
            sub_cols.append(required)

    overlay_ti = df[over_cols + ['date', 'bar_index', 'date_label']].copy()
    subpanel_ti = df[sub_cols].copy()

    return df, overlay_ti, subpanel_ti


def process_ohlc_frame(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Compute all indicators needed by the dashboard from raw OHLC bars."""

    if df.empty:
        empty = pd.DataFrame(columns=['date', 'open', 'high', 'low', 'close', 'bar_index', 'date_label'])
        return empty, empty.copy(), empty.copy()

    normalized = df.copy()
    normalized['date'] = pd.to_datetime(normalized['date'], errors='coerce')
    normalized = normalized.dropna(subset=['date']).sort_values('date').reset_index(drop=True)

    numeric_cols = ['open', 'high', 'low', 'close']
    normalized[numeric_cols] = normalized[numeric_cols].astype('float32')

    if len(normalized) < max(WINDOW):
        normalized['color'] = np.where(normalized['open'] < normalized['close'], 'orange', 'white')
        normalized['bar_index'] = np.arange(len(normalized), dtype='int32')
        normalized['date_label'] = normalized['date'].dt.strftime('%Y-%m-%d %H:%M:%S')
        return normalized, pd.DataFrame(), pd.DataFrame()

    normalized = ma_computation(normalized, TARGET, FEATURE, WINDOW)

    normalized["rsi"] = rsi(normalized[RSI_TARGET], RSI_WINDOW)
    normalized['rsi_ma'] = normalized['rsi'].rolling(RSI_MA_WINDOW).mean()

    atr = AverageTrueRange(
        high=normalized["high"],
        low=normalized["low"],
        close=normalized["close"],
        window=ATR_WINDOW)

    normalized["atr"] = atr.average_true_range()

    return data_processor(normalized, TARGET, sub_indicators)


def process_data(file: str):
    """Backward-compatible helper for one-time CSV demo loading."""

    return process_ohlc_frame(pd.read_csv(file))
