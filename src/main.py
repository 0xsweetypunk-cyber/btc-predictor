import argparse
import csv
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from . import config
from .data import load
from .model import MODELS, predict_next, walk_forward
from .telegram import format_signal, send

def log_path(asset):
    """BTC tetap di file lama; aset lain punya file sendiri."""
    name = "predictions.csv" if asset == "BTC" else f"predictions_{asset.lower()}.csv"
    return Path("data") / name


def signal(p, threshold):
    if p >= threshold:
        return "NAIK"
    if p <= 1 - threshold:
        return "TURUN"
    return "TIDAK YAKIN"


def evaluate(log, df, timeframe):
    """Bandingkan sinyal tercatat dengan candle berikutnya."""
    log = log[log["timeframe"] == timeframe].drop_duplicates(["candle", "model"], keep="first").copy()
    nxt = df.set_index("open_time")["close"].shift(-1)
    log["close_berikutnya"] = pd.to_datetime(log["candle"], utc=True).map(nxt)
    done = log[log["close_berikutnya"].notna() & (log["sinyal"] != "TIDAK YAKIN")]
    naik = done["close_berikutnya"] > done["close"]
    benar = naik == (done["sinyal"] == "NAIK")
    return len(done), float(benar.mean()) if len(done) else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["backtest", "predict", "evaluate"])
    ap.add_argument("--asset", choices=list(config.ASSETS), default="BTC")
    ap.add_argument("--timeframe", choices=config.TIMEFRAMES, default="1h")
    ap.add_argument("--model", choices=list(MODELS), default="logistic")
    a = ap.parse_args()

    symbol, coin = config.ASSETS[a.asset]
    log = log_path(a.asset)
    df, source = load(a.timeframe, symbol, coin, config.N_CANDLES)
    if a.command == "backtest":
        for name in MODELS:
            m = walk_forward(df, name, config.FEE, config.THRESHOLD)
            print({k: round(float(v), 4) if k != "model" else v for k, v in m.items()})
        return
    if a.command == "evaluate":
        if not log.exists():
            print("Belum ada riwayat prediksi")
            return
        n, acc = evaluate(pd.read_csv(log), df, a.timeframe)
        print(f"Sinyal yang sudah bisa dinilai: {n}, akurasi: {acc}")
        return

    p = predict_next(df, a.model)
    last = df.iloc[-1]
    row = {"dibuat": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "candle": last["open_time"].isoformat(), "timeframe": a.timeframe,
           "sumber": source, "model": a.model, "close": last["close"],
           "prob_naik": round(p, 4), "sinyal": signal(p, config.THRESHOLD)}
    log.parent.mkdir(exist_ok=True)
    new = not log.exists()
    with log.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=row.keys())
        if new:
            w.writeheader()
        w.writerow(row)
    print(a.asset, row)
    send(format_signal(a.asset, row))


if __name__ == "__main__":
    main()
