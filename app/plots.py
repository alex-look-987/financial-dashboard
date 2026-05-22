from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

WINDOW_BARS = 96

CANDLE_UP = "#ff9900"
CANDLE_DOWN = "#ffffff"
GRID_COLOR = "#202020"
PAPER_COLOR = "#000000"
TEXT_COLOR = "#f5f5f5"
SMA_COLORS = ["#1f77b4", "#2ca02c", "#d62728"]


def build_timeframe_figure(
    candles: pd.DataFrame,
    overlay: pd.DataFrame,
    subpanel: pd.DataFrame,
    title: str,
    follow_latest: bool = True,
    visible_bars: int = WINDOW_BARS,
) -> go.Figure:
    """Create the Plotly OHLC/indicator figure for one timeframe."""

    fig = make_subplots(
        rows=3,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.025,
        row_heights=[0.58, 0.21, 0.21],
    )

    if candles.empty:
        return _empty_figure(fig, title)

    x = candles["bar_index"]
    customdata = candles[["date_label"]].to_numpy()
    candle_hover = [
        (
            f"Date {row.date_label}<br>"
            f"Open {row.open:.5f}<br>"
            f"High {row.high:.5f}<br>"
            f"Low {row.low:.5f}<br>"
            f"Close {row.close:.5f}"
        )
        for row in candles.itertuples(index=False)
    ]

    fig.add_trace(
        go.Candlestick(
            x=x,
            open=candles["open"],
            high=candles["high"],
            low=candles["low"],
            close=candles["close"],
            name="OHLC",
            customdata=customdata,
            increasing={"line": {"color": CANDLE_UP}, "fillcolor": CANDLE_UP},
            decreasing={"line": {"color": CANDLE_DOWN}, "fillcolor": CANDLE_DOWN},
            hovertext=candle_hover,
            hoverinfo="text",
        ),
        row=1,
        col=1,
    )

    overlay_cols = [col for col in overlay.columns if col.startswith("close_mean_")]
    for col, color in zip(overlay_cols, SMA_COLORS):
        fig.add_trace(
            go.Scatter(
                x=overlay["bar_index"],
                y=overlay[col],
                mode="lines",
                line={"color": color, "width": 2},
                name=col,
                customdata=overlay[["date_label"]].to_numpy(),
                hovertemplate=f"Date %{{customdata[0]}}<br>{col} %{{y:.5f}}<extra></extra>",
            ),
            row=1,
            col=1,
        )

    if {"rsi", "rsi_ma"}.issubset(subpanel.columns):
        fig.add_trace(
            go.Scatter(
                x=subpanel["bar_index"],
                y=subpanel["rsi"],
                mode="lines",
                line={"color": CANDLE_UP, "width": 1.5},
                name="RSI",
                customdata=subpanel[["date_label"]].to_numpy(),
                hovertemplate="Date %{customdata[0]}<br>RSI %{y:.2f}<extra></extra>",
            ),
            row=2,
            col=1,
        )
        fig.add_trace(
            go.Scatter(
                x=subpanel["bar_index"],
                y=subpanel["rsi_ma"],
                mode="lines",
                line={"color": CANDLE_DOWN, "width": 1.5},
                name="RSI MA",
                customdata=subpanel[["date_label"]].to_numpy(),
                hovertemplate="Date %{customdata[0]}<br>RSI MA %{y:.2f}<extra></extra>",
            ),
            row=2,
            col=1,
        )

    if "atr" in subpanel.columns:
        fig.add_trace(
            go.Scatter(
                x=subpanel["bar_index"],
                y=subpanel["atr"],
                mode="lines",
                line={"color": CANDLE_DOWN, "width": 1.5},
                name="ATR",
                customdata=subpanel[["date_label"]].to_numpy(),
                hovertemplate="Date %{customdata[0]}<br>ATR %{y:.5f}<extra></extra>",
            ),
            row=3,
            col=1,
        )

    _style_figure(fig, title, candles, follow_latest, visible_bars)
    return fig


def build_message_figure(title: str, message: str) -> go.Figure:
    """Create a styled placeholder/error figure for startup and failures."""

    fig = make_subplots(
        rows=3,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.025,
        row_heights=[0.58, 0.21, 0.21],
    )
    fig.add_annotation(
        text=message,
        x=0.5,
        y=0.5,
        xref="paper",
        yref="paper",
        showarrow=False,
        font={"color": TEXT_COLOR, "size": 14},
    )
    _style_figure(fig, title, pd.DataFrame(), False, WINDOW_BARS)
    return fig


def _empty_figure(fig: go.Figure, title: str) -> go.Figure:
    return build_message_figure(title, "Waiting for market data")


def _style_figure(
    fig: go.Figure,
    title: str,
    candles: pd.DataFrame,
    follow_latest: bool,
    visible_bars: int,
) -> None:
    fig.update_layout(
        title={"text": title, "x": 0.01, "font": {"size": 15, "color": TEXT_COLOR}},
        plot_bgcolor=PAPER_COLOR,
        paper_bgcolor=PAPER_COLOR,
        font={"color": TEXT_COLOR, "size": 12},
        margin={"l": 20, "r": 58, "t": 36, "b": 28},
        height=920,
        dragmode="pan",
        hovermode="x unified",
        showlegend=True,
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.01,
            "xanchor": "right",
            "x": 1,
            "bgcolor": "rgba(0,0,0,0)",
        },
        uirevision="market-dashboard",
    )

    fig.update_xaxes(
        rangeslider_visible=False,
        showgrid=True,
        gridcolor=GRID_COLOR,
        zeroline=False,
        showspikes=True,
        spikecolor=TEXT_COLOR,
        spikethickness=1,
        spikedash="solid",
        spikemode="across",
    )
    fig.update_xaxes(showticklabels=False, row=1, col=1)
    fig.update_xaxes(showticklabels=False, row=2, col=1)

    fig.update_yaxes(
        side="right",
        showgrid=True,
        gridcolor=GRID_COLOR,
        zeroline=False,
        tickfont={"color": TEXT_COLOR},
    )

    if candles.empty:
        return

    tickvals, ticktext = _date_ticks(candles)
    fig.update_xaxes(tickvals=tickvals, ticktext=ticktext, row=3, col=1)

    if follow_latest:
        last_index = int(candles["bar_index"].iloc[-1])
        first_index = max(-0.5, last_index - visible_bars + 1 - 0.5)
        fig.update_xaxes(range=[first_index, last_index + 0.5])


def _date_ticks(df: pd.DataFrame, max_ticks: int = 8) -> tuple[list[int], list[str]]:
    if df.empty:
        return [], []

    positions = np.linspace(0, len(df) - 1, num=min(max_ticks, len(df)), dtype=int)
    tickvals = df["bar_index"].iloc[positions].astype(int).tolist()
    ticktext = pd.to_datetime(df["date"].iloc[positions]).dt.strftime("%d/%m/%Y %H:%M").tolist()
    return tickvals, ticktext
