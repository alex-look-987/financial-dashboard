# Financial Dashboard

Plotly Dash dashboard for streaming OHLC market data from Interactive Brokers tick data.

Start a local demo:

```powershell
python app.py EURUSD --source demo --dash-port 5000
```

Start against IB Gateway or TWS:

```powershell
python app.py EURUSD --source ib --tws-port 7496 --client-id 126 --dash-port 5000
```

Detailed documentation lives in [docs/readme.md](docs/readme.md).
