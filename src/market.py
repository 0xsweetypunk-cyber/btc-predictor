"""Laporan seluruh pasar spot USDT Binance, plus prediksi model BTC dan ETH."""
import argparse
import json
import statistics
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

from . import config
from .data import HL_URL, MS, load
from .main import signal
from .model import predict_next
from .telegram import send

API = "https://data-api.binance.vision/api/v3"
STABIL = {"USDC", "FDUSD", "TUSD", "USDP", "DAI", "BUSD", "USDE", "USD1", "EUR"}


def get(path, **params):
    r = requests.get(f"{API}/{path}", params=params, timeout=30)
    r.raise_for_status()
    return r.json()


def binance_changes(window):
    """{koin: perubahan %} untuk semua pasangan USDT yang aktif."""
    symbols = [t["symbol"] for t in get("ticker/24hr")
               if t["symbol"].endswith("USDT") and t["symbol"].isascii()
               and t["symbol"][:-4] not in STABIL and t["count"] > 0]
    out = {}
    for i in range(0, len(symbols), 100):
        batch = json.dumps(symbols[i:i + 100], separators=(",", ":"))
        for t in get("ticker", symbols=batch, windowSize=window, type="FULL"):
            if t["count"] > 0:
                out[t["symbol"][:-4]] = float(t["priceChangePercent"])
    return out


def hyperliquid_changes(window, n=50):
    """Cadangan: 50 koin teraktif Hyperliquid, dari candle terakhir yang sudah tutup."""
    def post(body):
        r = requests.post(HL_URL, json=body, timeout=30)
        r.raise_for_status()
        return r.json()

    meta, ctx = post({"type": "metaAndAssetCtxs"})
    ranked = sorted(zip(meta["universe"], ctx),
                    key=lambda x: float(x[1]["dayNtlVlm"]), reverse=True)
    now = int(time.time() * 1000)
    out = {}
    for asset, _ in ranked[:n]:
        req = {"coin": asset["name"], "interval": window,
               "startTime": now - 3 * MS[window], "endTime": now}
        done = [k for k in post({"type": "candleSnapshot", "req": req}) if k["T"] < now]
        if done:
            k = done[-1]
            out[asset["name"]] = (float(k["c"]) / float(k["o"]) - 1) * 100
        time.sleep(0.2)
    return out


def summarize(changes):
    naik = sum(v > 0 for v in changes.values())
    turun = sum(v < 0 for v in changes.values())
    total = len(changes)
    if naik / total >= 0.6:
        arah = "NAIK"
    elif turun / total >= 0.6:
        arah = "TURUN"
    else:
        arah = "CAMPURAN"
    urut = sorted(changes.items(), key=lambda x: x[1])
    return {"arah": arah, "naik": naik, "turun": turun, "total": total,
            "median": statistics.median(changes.values()),
            "teratas": [x for x in reversed(urut[-5:]) if x[1] > 0],
            "terbawah": [x for x in urut[:5] if x[1] < 0]}


def forecast(asset, window):
    try:
        df, _ = load(window, *config.ASSETS[asset], config.N_CANDLES)
        p = predict_next(df, "logistic")
    except (requests.RequestException, ValueError) as e:
        return f"{asset}: prediksi gagal ({type(e).__name__})"
    return f"{asset}: {signal(p, config.THRESHOLD)} (naik {p:.0%}, turun {1 - p:.0%})"


def daftar(items):
    return ", ".join(f"{k} {v:+.1f}%" for k, v in items) or "-"


def build_report(window, changes, source, forecasts):
    s = summarize(changes)
    wib = datetime.now(timezone(timedelta(hours=7))).strftime("%d-%m-%Y %H:%M WIB")
    utama = ", ".join(f"{a} {changes[a]:+.2f}%" for a in config.ASSETS if a in changes)
    return "\n".join([
        f"LAPORAN MARKET {window.upper()} ({wib})",
        f"Sumber: {source}, {s['total']} koin",
        "",
        f"SUDAH TERJADI dalam {window}: {s['arah']}",
        f"Naik {s['naik']} ({s['naik'] / s['total']:.0%}), "
        f"turun {s['turun']} ({s['turun'] / s['total']:.0%}), median {s['median']:+.2f}%",
        utama,
        f"Naik teratas: {daftar(s['teratas'])}",
        f"Turun teratas: {daftar(s['terbawah'])}",
        "",
        f"PREDIKSI model untuk candle {window} yang sedang berjalan:",
        *forecasts,
        "",
        "Bukan saran keuangan.",
    ])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--timeframe", choices=["1h", "4h"], default="1h")
    window = ap.parse_args().timeframe
    try:
        changes, source = binance_changes(window), "Binance spot USDT"
    except requests.RequestException as e:
        print(f"Binance gagal: {type(e).__name__}")
        changes, source = hyperliquid_changes(window), "Hyperliquid (50 teraktif)"
    if not changes:
        raise SystemExit("Tidak ada data pasar")
    report = build_report(window, changes, source, [forecast(a, window) for a in config.ASSETS])
    print(report)
    Path("data").mkdir(exist_ok=True)
    Path(f"data/market_{window}.md").write_text(report.replace("\n", "  \n"), encoding="utf-8")
    send(report)


if __name__ == "__main__":
    main()
