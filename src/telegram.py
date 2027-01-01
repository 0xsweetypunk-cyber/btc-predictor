import os

import requests


def send(text):
    """Kirim pesan jika TELEGRAM_TOKEN dan TELEGRAM_CHAT_ID tersedia."""
    token = os.getenv("TELEGRAM_TOKEN")
    chat_id = os.getenv("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        print("Telegram belum diatur; pesan tidak dikirim")
        return False
    try:
        r = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                          json={"chat_id": chat_id, "text": text}, timeout=20)
    except requests.RequestException as e:
        # jangan cetak isi error: URL-nya memuat token
        print(f"Telegram gagal: {type(e).__name__}")
        return False
    if not r.ok:
        print(f"Telegram gagal: HTTP {r.status_code}")
    return r.ok


def format_signal(asset, row):
    p = row["prob_naik"]
    return (f"{asset} {row['timeframe']}: {row['sinyal']}\n"
            f"Close: {row['close']:,.2f}\n"
            f"Peluang naik {p:.1%}, turun {1 - p:.1%}\n"
            f"Candle (UTC): {row['candle']}\n"
            f"Sumber: {row['sumber']}. Bukan saran keuangan.")


if __name__ == "__main__":
    print("Terkirim" if send("Tes: bot prediksi BTC sudah tersambung.") else "Belum terkirim")
