from __future__ import annotations

import argparse
import logging
import signal
from pathlib import Path

from app.dash_app import create_dash_app
from src.bootstrap import load_csv_bootstrap
from src.demo_feed import DemoTickFeed
from src.ib_stream import IBTickStream
from src.market_store import MarketStore


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Plotly Dash OHLC streaming dashboard")
    parser.add_argument("contract", nargs="?", default="EURUSD", help="Symbol/contract to display")
    parser.add_argument("--source", choices=["demo", "ib"], default="demo", help="Market data source")
    parser.add_argument("--host", default="127.0.0.1", help="IB Gateway/TWS host")
    parser.add_argument("--tws-port", type=int, default=7496, help="IB Gateway/TWS socket port")
    parser.add_argument("--client-id", type=int, default=126, help="IBAPI client id")
    parser.add_argument("--dash-host", default="127.0.0.1", help="Dash HTTP host")
    parser.add_argument("--dash-port", type=int, default=5000, help="Dash HTTP port")
    parser.add_argument("--refresh-ms", type=int, default=500, help="Dashboard refresh interval")
    parser.add_argument("--tick-type", default="MidPoint", choices=["MidPoint", "BidAsk"], help="IB tick type")
    return parser.parse_args()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    args = parse_args()
    symbol = args.contract.upper()
    root = Path(__file__).resolve().parent
    store = MarketStore()
    background_source = None

    if args.source == "ib":
        load_csv_bootstrap(store, symbol, root)
        background_source = IBTickStream(
            store=store,
            symbols=[symbol],
            host=args.host,
            port=args.tws_port,
            client_id=args.client_id,
            tick_type=args.tick_type,
        )
        background_source.start()
    else:
        load_csv_bootstrap(store, symbol, root)
        background_source = DemoTickFeed(store, symbol)
        background_source.start()

    def shutdown(_sig, _frame):
        if background_source is not None:
            background_source.stop()
        raise SystemExit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    dash_app = create_dash_app(store, symbol, refresh_ms=args.refresh_ms)
    dash_app.run(host=args.dash_host, port=args.dash_port, debug=False, use_reloader=False)


if __name__ == "__main__":
    main()
