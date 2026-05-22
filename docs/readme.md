# Financial Dashboard - Streaming OHLC

## Overview

This dashboard visualizes real-time OHLC market data with Plotly Dash. It keeps the original Bokeh dashboard behavior: multi-timeframe candles, SMA overlays, RSI, ATR, hover, pan, zoom, reset, right-side axes, dark theme, and latest-bar following.

The live path no longer reads CSV files for visualization. CSV files are only used as optional demo/bootstrap data. During live use, Interactive Brokers tick data is normalized, aggregated into OHLC bars in memory, and rendered by Dash from that market store.

## Features

- Tick-driven OHLC aggregation from IBAPI `reqTickByTickData`.
- Historical IB bars are loaded once only to seed chart context.
- Multi-timeframe dashboard: 1 min, 15 mins, 1 hour, 4 hours, 1 day, 1 week, 1 month.
- Overlay indicators: SMA close windows 3, 5, 8.
- Subpanels: RSI, RSI MA, ATR.
- Local demo mode with one-time CSV bootstrap plus simulated ticks.
- Local multi-contract launcher through `main.py`.

## Run

Install dependencies:

```powershell
python -m pip install -r requirements.txt
```

Run demo mode:

```powershell
python app.py EURUSD --source demo --dash-port 5000
```

Run with Interactive Brokers:

```powershell
python app.py EURUSD --source ib --tws-port 7496 --client-id 126 --dash-port 5000
```

Open:

```text
http://127.0.0.1:5000
```

## Architecture

```text
IBAPI tick stream or demo tick source
  -> normalized Tick
  -> thread-safe MarketStore
  -> OHLC aggregators for every timeframe
  -> indicator computation
  -> Plotly Dash figures
```

See [streaming.md](streaming.md) for the live data path and [development.md](development.md) for project commands.
