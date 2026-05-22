from __future__ import annotations

import argparse
import signal
import time

from src.ib_stream import IBTickStream
from src.market_store import MarketStore


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Standalone IB tick stream diagnostic")
    parser.add_argument("server_port", type=int, help="IB Gateway/TWS socket port")
    parser.add_argument("client_id", type=int, help="IBAPI client id")
    parser.add_argument("contract", help="Symbol/contract to stream")
    parser.add_argument("--host", default="127.0.0.1", help="IB Gateway/TWS host")
    parser.add_argument("--tick-type", default="MidPoint", choices=["MidPoint", "BidAsk"])
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    store = MarketStore()
    stream = IBTickStream(
        store=store,
        symbols=[args.contract.upper()],
        host=args.host,
        port=args.server_port,
        client_id=args.client_id,
        tick_type=args.tick_type,
    )
    stream.start()

    def shutdown(_sig, _frame):
        stream.stop()
        raise SystemExit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    while True:
        snapshot = store.snapshot(args.contract)
        status = snapshot["status"]
        print(
            f"{args.contract.upper()} {status['message']} "
            f"ticks={status['tick_count']} last={status['last_price']}"
        )
        time.sleep(5)


if __name__ == "__main__":
    main()
