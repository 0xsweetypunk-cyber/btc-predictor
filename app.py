import pandas as pd
import streamlit as st

from src import config
from src.data import load
from src.main import log_path, signal
from src.model import MODELS, predict_next, walk_forward

st.set_page_config(page_title="Prediksi crypto", layout="wide")
st.caption("Alat belajar, bukan saran keuangan.")

asset = st.sidebar.selectbox("Aset", list(config.ASSETS))
st.title(f"Prediksi arah {asset}")
tf = st.sidebar.selectbox("Timeframe", config.TIMEFRAMES)
name = st.sidebar.selectbox("Model", list(MODELS))


@st.cache_data(ttl=300)
def run(asset, tf, name):
    symbol, coin = config.ASSETS[asset]
    df, source = load(tf, symbol, coin, config.N_CANDLES)
    return (df, source, predict_next(df, name),
            walk_forward(df, name, config.FEE, config.THRESHOLD))


df, source, p, m = run(asset, tf, name)
a, b, d, c = st.columns(4)
a.metric("Harga close terakhir", f"{df['close'].iloc[-1]:,.0f}")
b.metric("Peluang naik (model)", f"{p:.1%}")
d.metric("Peluang turun (model)", f"{1 - p:.1%}")
c.metric("Sinyal", signal(p, config.THRESHOLD))
st.caption(f"Sumber: {source} · candle terakhir {df['open_time'].iloc[-1]}")
st.line_chart(df.set_index("open_time")["close"].tail(500))

st.subheader("Hasil walk-forward")
x, y, z = st.columns(3)
x.metric("Akurasi", f"{m['akurasi']:.1%}", f"{m['akurasi'] - m['akurasi_baseline']:+.1%} vs baseline")
y.metric("Return strategi", f"{m['return_strategi']:.1%}")
z.metric("Return beli-tahan", f"{m['return_buy_hold']:.1%}")

st.subheader("Akurasi sinyal TURUN")
u, v, w = st.columns(3)
u.metric("Jumlah sinyal TURUN", m["sinyal_turun"])
v.metric("Yang benar turun", f"{m['tepat_turun']:.1%}" if m["sinyal_turun"] else "-")
w.metric("Return long/short", f"{m['return_long_short']:.1%}")

LOG = log_path(asset)
if LOG.exists():
    st.subheader("Riwayat prediksi")
    st.dataframe(pd.read_csv(LOG).tail(50))
