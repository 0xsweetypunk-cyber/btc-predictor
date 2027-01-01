import time

import pandas as pd
import requests

BINANCE_URL = "https://data-api.binance.vision/api/v3/klines"
HL_URL = "https://api.hyperliquid.xyz/info"
MS = {"1h": 3_600_000, "4h": 14_400_000, "1d": 86_400_000}
COLS = ["open_time", "open", "high", "low", "close", "volume"]


def _frame(rows, interval):
    """Rapikan data dan buang candle yang belum tutup."""
    df = pd.DataFrame(rows, columns=COLS).astype(float)
    df["open_time"] = df["open_time"].astype("int64")
    df = df[df["open_time"] + MS[interval] <= int(time.time() * 1000)]
    df = df.drop_duplicates("open_time").sort_values("open_time")
    df["open_time"] = pd.to_datetime(df["open_time"], unit="ms", utc=True)
    return df.reset_index(drop=True)


def fetch_binance(symbol, interval, n):
    rows, end = [], None
    while len(rows) < n:
        params = {"symbol": symbol, "interval": interval, "limit": 1000}
        if end is not None:
            params["endTime"] = end
        r = requests.get(BINANCE_URL, params=params, timeout=20)
        r.raise_for_status()
        batch = r.json()
        if not batch:
            break
        rows = [k[:6] for k in batch] + rows
        end = batch[0][0] - 1
    return _frame(rows[-n:], interval)


def fetch_hyperliquid(coin, interval, n):
    end = int(time.time() * 1000)
    req = {"coin": coin, "interval": interval,
           "startTime": end - min(n, 5000) * MS[interval], "endTime": end}
    r = requests.post(HL_URL, json={"type": "candleSnapshot", "req": req}, timeout=20)
    r.raise_for_status()
    rows = [[k[x] for x in ("t", "o", "h", "l", "c", "v")] for k in r.json()]
    return _frame(rows, interval)


def load(interval, symbol, coin, n):
    """Binance dulu; Hyperliquid sebagai cadangan. Kembalikan (data, sumber)."""
    try:
        return fetch_binance(symbol, interval, n), "binance"
    except requests.RequestException as e:
        print(f"Binance gagal ({e}); pakai Hyperliquid")
        return fetch_hyperliquid(coin, interval, n), "hyperliquid"
