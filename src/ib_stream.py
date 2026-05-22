from __future__ import annotations

import logging
import threading
import time
from typing import Any

import pandas as pd
from ibapi.client import EClient
from ibapi.contract import Contract
from ibapi.wrapper import EWrapper

from src.contracts import build_contract
from src.market_store import MarketStore, Tick
from src.timeframes import DEFAULT_TIMEFRAMES, Timeframe

LOGGER = logging.getLogger(__name__)


class IBTickStream(EWrapper, EClient):
    """IBAPI client that seeds history once, then aggregates true tick data."""

    CONNECTION_ERRORS = {1100, 1101, 1102, 2103, 2105, 2110, 2157, 10182}
    FARM_STATUS_CODES = {2104, 2106, 2158}

    def __init__(
        self,
        store: MarketStore,
        symbols: list[str],
        host: str = "127.0.0.1",
        port: int = 7496,
        client_id: int = 126,
        tick_type: str = "MidPoint",
        timeframes: tuple[Timeframe, ...] = DEFAULT_TIMEFRAMES,
        keepalive_seconds: float = 3.0,
    ):
        EClient.__init__(self, self)
        self.store = store
        self.symbols = [symbol.upper() for symbol in symbols]
        self.host = host
        self.port = port
        self.client_id = client_id
        self.tick_type = tick_type
        self.timeframes = timeframes
        self.keepalive_seconds = keepalive_seconds
        self._lock = threading.RLock()
        self._next_req_id = 1
        self._started = False
        self._api_thread: threading.Thread | None = None
        self._keepalive_thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._history_req: dict[int, tuple[str, str]] = {}
        self._tick_req: dict[int, str] = {}
        self._history_rows: dict[int, list[dict[str, Any]]] = {}
        self._pending_history = 0

    def start(self) -> None:
        if self._started:
            return
        self._started = True
        self._stop.clear()
        for symbol in self.symbols:
            self.store.set_status(symbol, source="ib", connected=False, message="connecting")
        self._api_thread = threading.Thread(target=self._connect_and_run, name="ibapi-run-loop", daemon=True)
        self._api_thread.start()
        self._keepalive_thread = threading.Thread(target=self._keepalive, name="ibapi-keepalive", daemon=True)
        self._keepalive_thread.start()

    def stop(self) -> None:
        self._stop.set()
        for req_id in list(self._tick_req):
            try:
                self.cancelTickByTickData(req_id)
            except Exception:
                LOGGER.exception("Could not cancel tick-by-tick request %s", req_id)
        self.disconnect()

    def _connect_and_run(self) -> None:
        try:
            LOGGER.info("Connecting to IB at %s:%s with client id %s", self.host, self.port, self.client_id)
            self.connect(self.host, self.port, self.client_id)
            self.run()
        except Exception as exc:
            LOGGER.exception("IBAPI connection loop failed")
            for symbol in self.symbols:
                self.store.set_status(symbol, source="ib", connected=False, message=str(exc))

    def nextValidId(self, orderId: int) -> None:
        super().nextValidId(orderId)
        with self._lock:
            self._next_req_id = max(self._next_req_id, orderId)
        LOGGER.info("IB connection ready; next valid order id is %s", orderId)
        self._request_historical_seed()

    def historicalData(self, reqId: int, bar) -> None:
        if reqId not in self._history_rows:
            return
        self._history_rows[reqId].append(
            {
                "date": _parse_ib_bar_date(bar.date),
                "open": round(float(bar.open), 5),
                "high": round(float(bar.high), 5),
                "low": round(float(bar.low), 5),
                "close": round(float(bar.close), 5),
            }
        )

    def historicalDataEnd(self, reqId: int, start: str, end: str) -> None:
        symbol, timeframe_name = self._history_req.get(reqId, ("", ""))
        rows = self._history_rows.get(reqId, [])

        if symbol and timeframe_name and rows:
            self.store.seed_bars(symbol, timeframe_name, pd.DataFrame(rows))
            LOGGER.info("Loaded %s historical bars for %s %s", len(rows), symbol, timeframe_name)

        with self._lock:
            self._pending_history = max(0, self._pending_history - 1)
            finished = self._pending_history == 0

        if finished:
            for symbol in self.symbols:
                self.store.set_status(symbol, source="ib", connected=True, message="subscribing to ticks")
            self._subscribe_ticks()

    def tickByTickMidPoint(self, reqId: int, time: int, midPoint: float) -> None:
        symbol = self._tick_req.get(reqId)
        if symbol is None or midPoint <= 0:
            return
        self.store.apply_tick(
            Tick(
                symbol=symbol,
                timestamp=pd.Timestamp(time, unit="s"),
                price=float(midPoint),
                source="ib",
            )
        )

    def tickByTickBidAsk(
        self,
        reqId: int,
        time: int,
        bidPrice: float,
        askPrice: float,
        bidSize,
        askSize,
        tickAttribBidAsk,
    ) -> None:
        symbol = self._tick_req.get(reqId)
        if symbol is None or bidPrice <= 0 or askPrice <= 0:
            return
        size = float(getattr(bidSize, "decimal", bidSize) or 0) + float(getattr(askSize, "decimal", askSize) or 0)
        self.store.apply_tick(
            Tick(
                symbol=symbol,
                timestamp=pd.Timestamp(time, unit="s"),
                price=(float(bidPrice) + float(askPrice)) / 2,
                size=size,
                source="ib",
            )
        )

    def error(self, reqId: int, errorCode: int, errorString: str, advancedOrderRejectJson: str = "") -> None:
        if errorCode in self.FARM_STATUS_CODES:
            LOGGER.info("IBAPI status req=%s code=%s message=%s", reqId, errorCode, errorString)
            return

        LOGGER.warning("IBAPI error req=%s code=%s message=%s", reqId, errorCode, errorString)
        for symbol in self.symbols:
            self.store.set_status(symbol, source="ib", message=f"{errorCode}: {errorString}")
        if errorCode in self.CONNECTION_ERRORS:
            for symbol in self.symbols:
                self.store.set_status(symbol, source="ib", connected=False)

    def _request_historical_seed(self) -> None:
        requests: list[tuple[int, str, Timeframe, Contract]] = []
        with self._lock:
            for symbol in self.symbols:
                contract = build_contract(symbol)
                for timeframe in self.timeframes:
                    req_id = self._next_id()
                    self._history_req[req_id] = (symbol, timeframe.name)
                    self._history_rows[req_id] = []
                    requests.append((req_id, symbol, timeframe, contract))
            self._pending_history = len(requests)

        for req_id, symbol, timeframe, contract in requests:
            self.store.set_status(symbol, source="ib", connected=True, message=f"loading {timeframe.label}")
            LOGGER.info("Requesting historical seed for %s %s", symbol, timeframe.label)
            self.reqHistoricalData(
                req_id,
                contract,
                "",
                timeframe.ib_duration,
                timeframe.ib_bar_size,
                "MIDPOINT",
                0,
                1,
                False,
                [],
            )

    def _subscribe_ticks(self) -> None:
        for symbol in self.symbols:
            req_id = self._next_id()
            self._tick_req[req_id] = symbol
            self.reqTickByTickData(req_id, build_contract(symbol), self.tick_type, 0, False)
            LOGGER.info("Subscribed to %s tick-by-tick %s ticks", symbol, self.tick_type)
            self.store.set_status(symbol, source="ib", connected=True, message="streaming")

    def _next_id(self) -> int:
        req_id = self._next_req_id
        self._next_req_id += 1
        return req_id

    def _keepalive(self) -> None:
        while not self._stop.is_set():
            time.sleep(self.keepalive_seconds)
            if not self.isConnected() and not self._stop.is_set():
                for symbol in self.symbols:
                    self.store.set_status(symbol, source="ib", connected=False, message="disconnected")


def _parse_ib_bar_date(value: str) -> pd.Timestamp:
    text = str(value).strip()
    if text.isdigit() and len(text) == 8:
        return pd.to_datetime(text, format="%Y%m%d")
    parsed = pd.to_datetime(text, errors="coerce")
    if pd.isna(parsed):
        parsed = pd.to_datetime(text[:17], errors="coerce")
    return pd.Timestamp(parsed)
