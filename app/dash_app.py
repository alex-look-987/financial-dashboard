from __future__ import annotations

from pathlib import Path
import logging

from dash import Dash, Input, Output, State, dcc, html

from app.plots import WINDOW_BARS, build_message_figure, build_timeframe_figure
from app.processing import process_ohlc_frame
from app.themes import GRAPH_CONFIG
from src.market_store import MarketStore
from src.timeframes import DEFAULT_TIMEFRAMES

LOGGER = logging.getLogger(__name__)


def create_dash_app(
    store: MarketStore,
    symbol: str,
    refresh_ms: int = 500,
    visible_bars: int = WINDOW_BARS,
) -> Dash:
    """Build the Dash app around the live in-memory market store."""

    assets_folder = Path(__file__).parent / "assets"
    dash_app = Dash(__name__, title=f"{symbol.upper()} Dashboard", assets_folder=str(assets_folder))

    dash_app.layout = html.Main(
        className="dashboard-shell",
        children=[
            html.Header(
                className="topbar",
                children=[
                    html.Div(
                        className="identity",
                        children=[
                            html.H1(symbol.upper()),
                            html.Span("OHLC streaming dashboard"),
                        ],
                    ),
                    html.Div(
                        className="controls",
                        children=[
                            dcc.Checklist(
                                id="live-toggle",
                                className="toggle",
                                options=[{"label": "Live", "value": "live"}],
                                value=["live"],
                                inputClassName="toggle-input",
                                labelClassName="toggle-label",
                            ),
                            dcc.Checklist(
                                id="follow-toggle",
                                className="toggle",
                                options=[{"label": "Follow", "value": "follow"}],
                                value=["follow"],
                                inputClassName="toggle-input",
                                labelClassName="toggle-label",
                            ),
                            dcc.Input(
                                id="visible-bars",
                                className="bars-input",
                                type="number",
                                min=16,
                                max=500,
                                step=1,
                                value=visible_bars,
                            ),
                        ],
                    ),
                ],
            ),
            html.Div(
                id="status-strip",
                className="status-strip",
                children=_status_children(
                    {
                        "source": "dash",
                        "connected": False,
                        "last_price": None,
                        "tick_count": 0,
                        "last_tick_at": None,
                        "message": "waiting for first refresh",
                    }
                ),
            ),
            dcc.Interval(id="refresh-interval", interval=refresh_ms, n_intervals=0),
            html.Div(
                className="chart-stack",
                children=[
                    html.Section(
                        className="chart-band",
                        children=[
                            dcc.Graph(
                                id={"type": "timeframe-chart", "timeframe": timeframe.name},
                                className="market-graph",
                                figure=build_message_figure(timeframe.label, "Waiting for market data"),
                                config=GRAPH_CONFIG,
                            )
                        ],
                    )
                    for timeframe in DEFAULT_TIMEFRAMES
                ],
            ),
        ],
    )

    chart_outputs = [
        Output({"type": "timeframe-chart", "timeframe": timeframe.name}, "figure")
        for timeframe in DEFAULT_TIMEFRAMES
    ]

    @dash_app.callback(
        chart_outputs
        + [
            Output("status-strip", "children"),
            Output("refresh-interval", "disabled"),
        ],
        Input("refresh-interval", "n_intervals"),
        Input("live-toggle", "value"),
        Input("follow-toggle", "value"),
        State("visible-bars", "value"),
    )
    def refresh_dashboard(_n_intervals, live_values, follow_values, visible_bar_count):
        live_enabled = "live" in (live_values or [])
        try:
            follow_latest = "follow" in (follow_values or [])
            window = int(visible_bar_count or visible_bars)
            snapshot = store.snapshot(symbol)

            figures = []
            for timeframe in DEFAULT_TIMEFRAMES:
                candles, overlay, subpanel = process_ohlc_frame(snapshot["bars"][timeframe.name])
                figures.append(
                    build_timeframe_figure(
                        candles,
                        overlay,
                        subpanel,
                        title=timeframe.label,
                        follow_latest=follow_latest,
                        visible_bars=window,
                    )
                )

            return figures + [_status_children(snapshot["status"]), not live_enabled]
        except Exception as exc:
            LOGGER.exception("Dashboard refresh failed")
            figures = [
                build_message_figure(timeframe.label, f"Dashboard refresh failed: {exc}")
                for timeframe in DEFAULT_TIMEFRAMES
            ]
            status = {
                "source": "dash",
                "connected": False,
                "last_price": None,
                "tick_count": 0,
                "last_tick_at": None,
                "message": str(exc),
            }
            return figures + [_status_children(status), not live_enabled]

    return dash_app


def _status_children(status: dict) -> list[html.Span]:
    connected = "Connected" if status.get("connected") else "Disconnected"
    last_price = status.get("last_price")
    last_price_text = f"{last_price:.5f}" if isinstance(last_price, (float, int)) else "-"

    return [
        html.Span(f"Source: {status.get('source', '-')}"),
        html.Span(connected),
        html.Span(f"Last: {last_price_text}"),
        html.Span(f"Ticks: {status.get('tick_count', 0)}"),
        html.Span(f"Updated: {status.get('last_tick_at') or '-'}"),
        html.Span(status.get("message") or ""),
    ]
