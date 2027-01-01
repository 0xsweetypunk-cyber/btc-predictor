import numpy as np
import pandas as pd

from src.features import make_features, make_target


def sample(n=300):
    rng = np.random.default_rng(0)
    close = 50_000 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
    return pd.DataFrame({
        "open_time": pd.date_range("2026-01-01", periods=n, freq="h", tz="UTC"),
        "open": close, "high": close * 1.01, "low": close * 0.99,
        "close": close, "volume": rng.uniform(10, 100, n)})


def test_fitur_tidak_mengintip_masa_depan():
    df = sample()
    penuh = make_features(df).iloc[:200]
    terpotong = make_features(df.iloc[:200])
    pd.testing.assert_frame_equal(penuh, terpotong)


def test_target_baris_terakhir_kosong():
    y = make_target(sample())
    assert np.isnan(y.iloc[-1])
    assert y.iloc[:-1].notna().all()
