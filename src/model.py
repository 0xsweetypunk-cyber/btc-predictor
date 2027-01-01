import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, roc_auc_score
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .features import make_features, make_target

MODELS = {
    "logistic": lambda: make_pipeline(
        SimpleImputer(), StandardScaler(), LogisticRegression(C=0.1, max_iter=1000)),
    "boosting": lambda: HistGradientBoostingClassifier(
        max_depth=3, learning_rate=0.02, max_iter=200,
        min_samples_leaf=100, early_stopping=False, random_state=42),
}


def dataset(df):
    X, y = make_features(df), make_target(df)
    ok = X.notna().all(axis=1) & y.notna()
    return X[ok], y[ok].astype(int)


def walk_forward(df, name, fee, threshold, splits=5):
    """Latih pada masa lalu, uji pada periode sesudahnya, berulang."""
    X, y = dataset(df)
    nxt_ret = (df["close"].shift(-1) / df["close"] - 1).loc[X.index]
    probs, truth, base, rets = [], [], [], []
    for tr, te in TimeSeriesSplit(n_splits=splits, gap=1).split(X):
        model = MODELS[name]().fit(X.iloc[tr], y.iloc[tr])
        probs.extend(model.predict_proba(X.iloc[te])[:, 1])
        truth.extend(y.iloc[te])
        majority = int(y.iloc[tr].mean() >= 0.5)
        base.extend([majority] * len(te))
        rets.extend(nxt_ret.iloc[te])
    probs, rets = np.array(probs), np.array(rets)
    pos = (probs >= threshold).astype(float)          # long atau di luar pasar
    net = pos * rets - np.abs(np.diff(pos, prepend=0)) * fee
    # skenario long/short: TURUN berarti posisi short
    turun = probs <= 1 - threshold
    ls = pos - turun.astype(float)
    net_ls = ls * rets - np.abs(np.diff(ls, prepend=0)) * fee
    tepat_turun = float(np.mean(np.array(truth)[turun] == 0)) if turun.any() else np.nan
    return {
        "sinyal_turun": int(turun.sum()),
        "tepat_turun": tepat_turun,
        "return_long_short": np.prod(1 + net_ls) - 1,
        "model": name,
        "akurasi": accuracy_score(truth, probs >= 0.5),
        "akurasi_baseline": accuracy_score(truth, base),
        "auc": roc_auc_score(truth, probs),
        "return_strategi": np.prod(1 + net) - 1,
        "return_buy_hold": np.prod(1 + rets) - 1,
        "jumlah_uji": len(truth),
    }


def predict_next(df, name):
    X, y = dataset(df)
    model = MODELS[name]().fit(X, y)
    last = make_features(df).iloc[[-1]]
    return float(model.predict_proba(last)[0, 1])
