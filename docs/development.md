# Development

## Commands

Install:

```powershell
python -m pip install -r requirements.txt
```

Run the Dash app in demo mode:

```powershell
python app.py EURUSD --source demo --dash-port 5000
```

Run the Dash app against TWS or IB Gateway:

```powershell
python app.py EURUSD --source ib --tws-port 7496 --client-id 126 --dash-port 5000
```

The command runs the Dash server in the foreground, so the terminal remains occupied until you press `Ctrl+C`. Once startup succeeds, the dashboard is available at the selected `--dash-port`.

Run the standalone IB stream diagnostic:

```powershell
python streaming_data.py 7496 126 EURUSD
```

Compile-check Python files:

```powershell
python -m compileall app src app.py main.py streaming_data.py
```

## Main Modules

- `app.py`: Dash entry point and data-source selection.
- `main.py`: launches one Dash process per configured contract.
- `app/dash_app.py`: Dash layout and callbacks.
- `app/plots.py`: Plotly figure construction.
- `app/processing.py`: indicator computation and plotting-ready dataframe preparation.
- `src/ib_stream.py`: IBAPI historical seed plus tick subscription.
- `src/market_store.py`: in-memory OHLC aggregation and snapshot state.
- `src/demo_feed.py`: local random-walk tick source for demos.
