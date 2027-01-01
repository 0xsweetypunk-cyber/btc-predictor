import pandas as pd
import streamlit as st

from src import config
from src.data import load
from src.main import LOG, signal
from src.model import MODELS, predict_next, walk_forward

st.set_page_config(page_title="Prediksi BTC", layout="wide")
st.title("Prediksi arah BTC")
st.caption("Alat belajar, bukan saran keuangan.")

tf = st.sidebar.selectbox("Timeframe", config.TIMEFRAMES)
name = st.sidebar.selectbox("Model", list(MODELS))


@st.cache_data(ttl=300)
def run(tf, name):
    df, source = load(tf, config.SYMBOL, config.HL_COIN, config.N_CANDLES)
    return (df, source, predict_next(df, name),
            walk_forward(df, name, config.FEE, config.THRESHOLD))


df, source, p, m = run(tf, name)
a, b, c = st.columns(3)
a.metric("Harga close terakhir", f"{df['close'].iloc[-1]:,.0f}")
b.metric("Peluang naik (model)", f"{p:.1%}")
c.metric("Sinyal", signal(p, config.THRESHOLD))
st.caption(f"Sumber: {source} · candle terakhir {df['open_time'].iloc[-1]}")
st.line_chart(df.set_index("open_time")["close"].tail(500))

st.subheader("Hasil walk-forward")
x, y, z = st.columns(3)
x.metric("Akurasi", f"{m['akurasi']:.1%}", f"{m['akurasi'] - m['akurasi_baseline']:+.1%} vs baseline")
y.metric("Return strategi", f"{m['return_strategi']:.1%}")
z.metric("Return beli-tahan", f"{m['return_buy_hold']:.1%}")

if LOG.exists():
    st.subheader("Riwayat prediksi")
    st.dataframe(pd.read_csv(LOG).tail(50))
