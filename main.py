from __future__ import annotations

import sys
import time
import signal
import subprocess


SERVER_PORT = "7496"

forex = {
    "EURUSD": [126, "5000", SERVER_PORT],
    # "GBPUSD": [124, "5101", SERVER_PORT],
}


def run_dashboard(contract: str, dash_port: str, server_port: str, client_id: int, source: str = "demo"):
    """Start one Dash dashboard process for a contract."""

    return subprocess.Popen(
        [
            sys.executable,
            "app.py",
            contract,
            "--source",
            source,
            "--dash-port",
            dash_port,
            "--tws-port",
            server_port,
            "--client-id",
            str(client_id),
        ]
    )


if __name__ == "__main__":
    processes: list[subprocess.Popen] = []

    for contract, (client_id, dash_port, server_port) in forex.items():
        processes.append(run_dashboard(contract, dash_port, server_port, client_id))
        print(f"Dashboard for {contract} running on http://127.0.0.1:{dash_port}")

    def handler(_sig, _frame):
        print("\nStopping dashboard processes...")
        for process in processes:
            if process.poll() is None:
                process.terminate()
        time.sleep(1)
        for process in processes:
            if process.poll() is None:
                process.kill()
        sys.exit(0)

    signal.signal(signal.SIGINT, handler)
    signal.signal(signal.SIGTERM, handler)

    print("Press Ctrl+C to stop everything.")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        handler(None, None)
