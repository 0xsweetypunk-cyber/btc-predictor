"""Pantau jejak "smart money" BTC dari data publik. Hanya membaca, tidak order."""
import json
import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

from .data import HL_URL
from .telegram import send

FAPI = "https://fapi.binance.com/futures/data"
STATE = Path("data/smart_money_state.json")
REPORT = Path("data/smart_money.md")
MIN_USD = float(os.getenv("SMART_MIN_USD") or 1_000_000)


def hl(body):
    r = requests.post(HL_URL, json=body, timeout=30)
    r.raise_for_status()
    return r.json()


def market():
    meta, ctx = hl({"type": "metaAndAssetCtxs"})
    i = [a["name"] for a in meta["universe"]].index("BTC")
    c = ctx[i]
    return {"harga": float(c["markPx"]), "oi": float(c["openInterest"]),
            "funding": float(c["funding"])}


def btc_position(address):
    """Ukuran posisi BTC dompet: positif = long, negatif = short."""
    state = hl({"type": "clearinghouseState", "user": address})
    for p in state["assetPositions"]:
        if p["position"]["coin"] == "BTC":
            return float(p["position"]["szi"])
    return 0.0


def binance_ratio(path, field):
    try:
        r = requests.get(f"{FAPI}/{path}", timeout=20,
                         params={"symbol": "BTCUSDT", "period": "1h", "limit": 1})
        r.raise_for_status()
        return float(r.json()[-1][field])
    except (requests.RequestException, ValueError, KeyError, IndexError):
        return None


def read_oi(price_now, price_old, oi_now, oi_old):
    if price_now == price_old or abs(oi_now / oi_old - 1) < 0.001:
        return "belum ada perubahan berarti"
    naik, tambah = price_now > price_old, oi_now > oi_old
    if naik:
        return "posisi baru mendorong kenaikan" if tambah else "kemungkinan short menutup posisi"
    return "posisi short baru mulai masuk" if tambah else "kemungkinan long keluar"


def wallets():
    raw = os.getenv("SMART_WALLETS", "")
    return [a.lower() for a in re.findall(r"0x[0-9a-fA-F]{40}(?![0-9a-fA-F])", raw)]


def describe(size):
    if size == 0:
        return "tidak ada posisi"
    return f"{'LONG' if size > 0 else 'SHORT'} {abs(size):,.2f} BTC"


def wallet_change(address, size, old, price):
    """Teks peringatan, atau None jika perubahannya kecil."""
    if old is None or abs(size - old) * price < MIN_USD:
        return None
    short = f"{address[:6]}...{address[-4:]}"
    return (f"{short}: {describe(old)} -> {describe(size)} "
            f"(berubah ${abs(size - old) * price / 1e6:,.1f} juta)")


def main():
    old = json.loads(STATE.read_text()) if STATE.exists() else {}
    now = market()
    wib = datetime.now(timezone(timedelta(hours=7))).strftime("%d-%m-%Y %H:%M WIB")
    lines = [f"SMART MONEY BTC ({wib})", f"Harga: {now['harga']:,.0f}",
             f"Funding per jam (Hyperliquid): {now['funding']:.4%}"]
    if "oi" in old:
        lines.append(f"Open interest: {now['oi']:,.0f} BTC "
                     f"({now['oi'] / old['oi'] - 1:+.2%} sejak cek terakhir), "
                     f"{read_oi(now['harga'], old['harga'], now['oi'], old['oi'])}")
    else:
        lines.append(f"Open interest: {now['oi']:,.0f} BTC (catatan awal)")

    top = binance_ratio("topLongShortPositionRatio", "longShortRatio")
    taker = binance_ratio("takerlongshortRatio", "buySellRatio")
    lines.append("Trader teratas Binance, long/short: "
                 + ("tidak tersedia" if top is None else f"{top:.2f}"))
    lines.append("Taker beli/jual 1h: "
                 + ("tidak tersedia" if taker is None else f"{taker:.2f}"))

    saved = old.get("dompet", {})
    positions, alerts, current = {}, [], []
    for a in wallets():
        try:
            size = btc_position(a)
        except (requests.RequestException, KeyError, ValueError) as e:
            current.append(f"{a[:6]}...{a[-4:]}: gagal dibaca ({type(e).__name__})")
            if a in saved:
                positions[a] = saved[a]
            continue
        current.append(f"{a[:6]}...{a[-4:]}: {describe(size)}")
        alert = wallet_change(a, size, saved.get(a), now["harga"])
        if alert:
            alerts.append(alert)
        # acuan baru hanya saat pertama kali atau setelah peringatan,
        # agar penambahan bertahap tetap terdeteksi
        positions[a] = size if alert or a not in saved else saved[a]

    lines += ["", "Dompet dipantau:", *(current or ["belum diatur (SMART_WALLETS)"])]
    if alerts:
        lines += ["", "PERUBAHAN BESAR:", *alerts]
    lines += ["", "Indikator, bukan kepastian arah. Bukan saran keuangan."]
    report = "\n".join(lines)
    print(report)
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps({**now, "dompet": positions}))
    REPORT.write_text(report.replace("\n", "  \n"), encoding="utf-8")
    send(report[:4000])


if __name__ == "__main__":
    main()
