import numpy as np
import pandas as pd


def make_features(df):
    """Semua fitur di baris t hanya memakai data sampai candle t."""
    c, v = df["close"], df["volume"]
    f = pd.DataFrame(index=df.index)
    for k in (1, 3, 6, 12, 24):
        f[f"ret_{k}"] = c.pct_change(k)
    ret = c.pct_change()
    f["vol_12"] = ret.rolling(12).std()
    f["vol_48"] = ret.rolling(48).std()
    for span in (12, 26, 50):
        f[f"ema_{span}"] = c / c.ewm(span=span, adjust=False).mean() - 1
    delta = c.diff()
    up = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    down = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    f["rsi_14"] = 100 * up / (up + down)
    f["range"] = (df["high"] - df["low"]) / c
    f["volume_z"] = (v - v.rolling(48).mean()) / v.rolling(48).std()
    hour = df["open_time"].dt.hour
    f["hour_sin"] = np.sin(2 * np.pi * hour / 24)
    f["hour_cos"] = np.cos(2 * np.pi * hour / 24)
    return f.replace([np.inf, -np.inf], np.nan)


def make_target(df):
    """1 jika close candle berikutnya naik. Baris terakhir belum punya jawaban."""
    nxt = df["close"].shift(-1)
    return (nxt > df["close"]).astype(float).where(nxt.notna())
