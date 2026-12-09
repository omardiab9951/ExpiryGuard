"""Feature engineering shared by training and serving.

Everything is computed from a (products x days) matrix of daily units sold,
so the exact same code runs offline (training) and inside the API (serving).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

HORIZONS = [14, 30, 60, 90, 180, 365]          # days ahead the model is trained on
WINDOWS = [7, 14, 28, 56, 91, 182, 364]        # look-back windows (days)
CAT_COLS = ["category", "route_group", "unit"]
MAX_GAP = 730                                  # cap for "days since" features

FEATURES = (
    [f"rate_{w}" for w in WINDOWS]
    + ["saledays_28", "saledays_91", "saledays_364",
       "days_since_last_sale", "days_since_first_sale", "history_days",
       "rate_same_window_last_year", "rate_trend_28_vs_364",
       "horizon", "doy_sin", "doy_cos", "log_price_egp",
       # out-of-stock awareness: a day with an empty shelf says nothing about demand
       "instock_28", "instock_91", "instock_364",
       "rate_instock_28", "rate_instock_91", "rate_instock_364", "stock_now_flag",
       "store_trend", "cv_91", "qty_per_saleday"]
    + CAT_COLS
)


def daily_matrix(sales: pd.DataFrame, products: list[str], start, end) -> np.ndarray:
    """sales: columns drug_code, date, quantity -> float array [n_products, n_days]."""
    days = pd.date_range(start, end, freq="D")
    s = sales[["drug_code", "date", "quantity"]].copy()
    s["date"] = pd.to_datetime(s["date"]).dt.normalize()
    s = s[(s["date"] >= days[0]) & (s["date"] <= days[-1]) & s["drug_code"].isin(products)]
    p_idx = pd.Index(products).get_indexer(s["drug_code"])
    d_idx = (s["date"] - days[0]).dt.days.to_numpy()
    mat = np.zeros((len(products), len(days)), dtype=np.float64)
    np.add.at(mat, (p_idx, d_idx), s["quantity"].to_numpy(dtype=float))
    return np.clip(mat, 0, None)


def stock_matrix(stock: pd.DataFrame, products: list[str], start, end) -> np.ndarray:
    """stock: columns drug_code, date, on_hand (end-of-day balance on the days it changed).
    Returns units on hand [n_products, n_days], carried forward between records."""
    days = pd.date_range(start, end, freq="D")
    x = stock[["drug_code", "date", "on_hand"]].copy()
    x["date"] = pd.to_datetime(x["date"]).dt.normalize().clip(lower=days[0])
    x = x[(x["date"] <= days[-1]) & x["drug_code"].isin(products)]
    pv = x.pivot_table(index="drug_code", columns="date", values="on_hand", aggfunc="last")
    pv = pv.reindex(index=products, columns=days).ffill(axis=1).fillna(0).clip(lower=0)
    return pv.to_numpy(dtype=float)


def baseline_rate(X: pd.DataFrame) -> np.ndarray:
    """Simple recent-average forecast (units/day). The model learns a correction to it."""
    return 0.5 * X["rate_91"].to_numpy() + 0.5 * X["rate_364"].to_numpy() + 1e-3


class History:
    """Pre-computed cumulative sums so any window sum is O(1)."""

    def __init__(self, mat: np.ndarray, start, stock: np.ndarray | None = None,
                 store_total: np.ndarray | None = None):
        """stock: optional on-hand matrix (same shape); without it every day counts as in stock.
        store_total: optional daily units sold by the whole pharmacy (defaults to mat's total)."""
        self.start = pd.Timestamp(start)
        self.n_products, self.n_days = mat.shape
        z = np.zeros((self.n_products, 1))
        self.cum = np.hstack([z, np.cumsum(mat, axis=1)])
        sold = mat > 0
        self.cum_days = np.hstack([z, np.cumsum(sold, axis=1)])
        idx = np.where(sold, np.arange(self.n_days)[None, :], -1)
        self.last_sale = np.maximum.accumulate(idx, axis=1)           # last sale day index <= t
        first = np.where(sold.any(axis=1), sold.argmax(axis=1), -1)
        self.first_sale = first
        self.stock = stock
        instock = np.ones_like(mat) if stock is None else ((stock > 0) | sold).astype(float)
        self.cum_instock = np.hstack([z, np.cumsum(instock, axis=1)])
        self.cum_sq = np.hstack([z, np.cumsum(mat ** 2, axis=1)])
        tot = mat.sum(axis=0) if store_total is None else np.asarray(store_total, dtype=float)
        self.cum_store = np.concatenate([[0.0], np.cumsum(tot)])

    def window_sum(self, cum, t: int, w: int) -> np.ndarray:
        lo = max(0, t + 1 - w)
        return cum[:, t + 1] - cum[:, lo]

    def future_sum(self, t: int, h: int) -> np.ndarray:
        return self.cum[:, t + 1 + h] - self.cum[:, t + 1]


def build_features(hist: History, t: int, horizon: int, static: pd.DataFrame) -> pd.DataFrame:
    """Features for every product at origin day index `t` (last fully known day).

    static: one row per product (same order as the matrix) with columns
            category, route_group, unit, unit_price_egp.
    """
    avail = t + 1                                   # days of history we actually have
    f = {}
    for w in WINDOWS:
        f[f"rate_{w}"] = hist.window_sum(hist.cum, t, w) / min(w, avail)
    for w in (28, 91, 364):
        f[f"saledays_{w}"] = hist.window_sum(hist.cum_days, t, w) / min(w, avail)

    last = hist.last_sale[:, t]
    f["days_since_last_sale"] = np.where(last >= 0, np.minimum(t - last, MAX_GAP), np.nan)
    first = hist.first_sale
    seen = (first >= 0) & (first <= t)
    f["days_since_first_sale"] = np.where(seen, np.minimum(t - first, MAX_GAP), np.nan)
    f["history_days"] = np.full(hist.n_products, min(avail, MAX_GAP), dtype=float)

    # demand in the same calendar window one year ago (captures seasonality)
    lo = t + 1 - 364
    if lo >= 0:
        hi = min(lo + horizon, t + 1)
        f["rate_same_window_last_year"] = (hist.cum[:, hi] - hist.cum[:, lo]) / max(hi - lo, 1)
    else:
        f["rate_same_window_last_year"] = np.full(hist.n_products, np.nan)
    f["rate_trend_28_vs_364"] = f["rate_28"] / (f["rate_364"] + 1e-6)

    f["horizon"] = np.full(hist.n_products, float(horizon))
    mid = hist.start + pd.Timedelta(days=t + 1 + horizon / 2)        # middle of forecast window
    ang = 2 * np.pi * mid.dayofyear / 365.25
    f["doy_sin"] = np.full(hist.n_products, np.sin(ang))
    f["doy_cos"] = np.full(hist.n_products, np.cos(ang))
    f["log_price_egp"] = np.log1p(static["unit_price_egp"].to_numpy(dtype=float))

    for w in (28, 91, 364):
        n_in = hist.window_sum(hist.cum_instock, t, w)
        f[f"instock_{w}"] = n_in / min(w, avail)
        f[f"rate_instock_{w}"] = hist.window_sum(hist.cum, t, w) / np.maximum(n_in, 1)
    f["stock_now_flag"] = (np.ones(hist.n_products) if hist.stock is None
                           else (hist.stock[:, t] > 0).astype(float))
    s28 = (hist.cum_store[t + 1] - hist.cum_store[max(0, t + 1 - 28)]) / min(28, avail)
    s364 = (hist.cum_store[t + 1] - hist.cum_store[max(0, t + 1 - 364)]) / min(364, avail)
    f["store_trend"] = np.full(hist.n_products, s28 / max(s364, 1e-6))
    n91 = min(91, avail)
    m91 = hist.window_sum(hist.cum, t, 91) / n91
    var = np.maximum(hist.window_sum(hist.cum_sq, t, 91) / n91 - m91 ** 2, 0)
    f["cv_91"] = np.sqrt(var) / (m91 + 1e-6)
    f["qty_per_saleday"] = hist.window_sum(hist.cum, t, 364) / np.maximum(
        hist.window_sum(hist.cum_days, t, 364), 1)

    X = pd.DataFrame(f)
    for c in CAT_COLS:
        X[c] = static[c].to_numpy()
    return X[FEATURES]


def encode_categories(X: pd.DataFrame, categories: dict[str, list[str]]) -> pd.DataFrame:
    """Fix category levels to the ones seen in training (unknown -> NaN)."""
    X = X.copy()
    for c in CAT_COLS:
        X[c] = pd.Categorical(X[c], categories=categories[c])
    return X
