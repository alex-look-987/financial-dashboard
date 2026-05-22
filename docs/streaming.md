# Streaming Data Path

## Why Tick Data

The old Bokeh version used `reqHistoricalData(..., keepUpToDate=True)` and handled `historicalDataUpdate`. That updates unfinished bars, but it is not a true tick stream. The new implementation uses `reqTickByTickData` so every incoming price tick can update the current OHLC bar.

## Live Source

`src.ib_stream.IBTickStream` performs two steps:

1. Loads historical bars once with `reqHistoricalData(..., keepUpToDate=False)` so each chart starts with enough context for indicators.
2. Subscribes to true tick data with `reqTickByTickData`.

For FX symbols such as `EURUSD`, the default tick type is `MidPoint`. `BidAsk` is also supported and is converted to a midpoint price.

## Aggregation

Every normalized tick is sent to `src.market_store.MarketStore`. The store fans the tick out to each timeframe aggregator:

- 1 min
- 15 mins
- 1 hour
- 4 hours
- 1 day
- 1 week
- 1 month

If the tick belongs to the current bar, the aggregator updates high, low, close, volume, and tick count. If it belongs to a new bucket, a new OHLC bar is opened.

## CSV Policy

CSV is not part of the live visualization transport. Demo mode can load sample CSV files once at startup, then a `DemoTickFeed` updates the in-memory store. IB mode also attempts the same one-time CSV warm start if matching files exist, so the dashboard can show recent context while TWS historical requests are loading. After startup, all live updates come from the in-memory tick aggregation path.
