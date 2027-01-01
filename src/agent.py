"""Agen AI: membaca hasil model lewat "alat", lalu menjelaskannya.

Agen hanya membaca data. Ia tidak bisa mengubah sinyal atau melakukan order.
"""
import json
import os
from pathlib import Path

import pandas as pd
import requests

from . import config
from .data import load
from .main import evaluate, log_path, signal
from .model import predict_next, walk_forward
from .telegram import send

URL = os.getenv("LLM_URL") or "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
MODEL = os.getenv("LLM_MODEL") or "gemini-3.8-flash"

SYSTEM = """Anda analis yang membantu membaca model prediksi BTC.
Panggil alat untuk timeframe 1h, 4h, dan 1d sebelum menyimpulkan.
Gunakan hanya angka dari alat. Jangan mengarang berita atau harga.
Jika akurasi tidak melebihi baseline, katakan sinyal itu tidak bisa diandalkan.
Jawab dalam bahasa Indonesia, maksimal 120 kata, tanpa ajakan membeli atau menjual."""


def analyze(timeframe):
    df, source = load(timeframe, *config.ASSETS["BTC"], config.N_CANDLES)
    p = predict_next(df, "logistic")
    m = walk_forward(df, "logistic", config.FEE, config.THRESHOLD)
    n, acc = 0, None
    log = log_path("BTC")
    if log.exists():
        n, acc = evaluate(pd.read_csv(log), df, timeframe)
    return {"timeframe": timeframe, "sumber": source,
            "close": round(float(df["close"].iloc[-1]), 2),
            "prob_naik": round(p, 3), "sinyal": signal(p, config.THRESHOLD),
            "akurasi_uji": round(float(m["akurasi"]), 3),
            "akurasi_baseline": round(float(m["akurasi_baseline"]), 3),
            "sinyal_nyata_dinilai": n,
            "akurasi_nyata": None if acc is None else round(acc, 3)}


TOOLS = [{"type": "function", "function": {
    "name": "analisis_btc",
    "description": "Sinyal model, hasil uji, dan rekam jejak BTC untuk satu timeframe.",
    "parameters": {"type": "object", "required": ["timeframe"],
                   "properties": {"timeframe": {"type": "string", "enum": config.TIMEFRAMES}}}}}]


def ask_ai(results, key, max_steps=6):
    """Loop agen: model memilih alat, kode menjalankannya, sampai ada jawaban."""
    messages = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": "Buat analisis BTC saat ini."}]
    for _ in range(max_steps):
        r = requests.post(URL, headers={"Authorization": f"Bearer {key}"}, timeout=90,
                          json={"model": MODEL, "messages": messages, "tools": TOOLS})
        r.raise_for_status()
        msg = r.json()["choices"][0]["message"]
        calls = msg.get("tool_calls")
        if not calls:
            return msg.get("content")
        messages.append(msg)
        for call in calls:
            try:
                tf = json.loads(call["function"]["arguments"])["timeframe"]
                out = results[tf]
            except (KeyError, ValueError, TypeError):
                out = {"error": "timeframe tidak dikenal"}
            messages.append({"role": "tool", "tool_call_id": call["id"],
                             "content": json.dumps(out)})
    return None


def table(results):
    """Angka ditulis oleh kode, bukan oleh AI."""
    lines = []
    for r in results.values():
        lemah = "" if r["akurasi_uji"] > r["akurasi_baseline"] else " (tidak andal)"
        lines.append(f"{r['timeframe']}: {r['sinyal']}{lemah}, naik {r['prob_naik']:.1%}, "
                     f"uji {r['akurasi_uji']:.1%} vs baseline {r['akurasi_baseline']:.1%}")
    return "\n".join(lines)


def main():
    results = {tf: analyze(tf) for tf in config.TIMEFRAMES}
    key = os.getenv("LLM_API_KEY")
    note = None
    if key:
        try:
            note = ask_ai(results, key)
        except (requests.RequestException, KeyError, IndexError, ValueError) as e:
            status = getattr(getattr(e, "response", None), "status_code", "")
            print(f"AI gagal: {type(e).__name__} {status}")
    report = (f"Laporan agen BTC (close {results['1h']['close']:,.2f})\n\n{table(results)}\n\n"
              f"{note or 'Komentar AI tidak tersedia.'}\n\nBukan saran keuangan.")
    print(report)
    Path("data").mkdir(exist_ok=True)
    Path("data/agent_report.md").write_text(report, encoding="utf-8")
    send(report[:4000])


if __name__ == "__main__":
    main()
