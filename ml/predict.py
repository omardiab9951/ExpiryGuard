"""Serving-side logic: demand forecast -> expiry risk -> suggested action.

Usage inside the FastAPI app:

    from ml.predict import ExpiryRiskModel
    model = ExpiryRiskModel.load("models/expiryguard_model.joblib")   # once at startup
    result = model.score_batches(batches_df, sales_df, products_df, as_of="2025-12-31")
"""
from __future__ import annotations

from dataclasses import dataclass, field

import joblib
import numpy as np
import pandas as pd

from .features import (HORIZONS, History, baseline_rate, build_features, daily_matrix,
                       encode_categories, stock_matrix)

HISTORY_DAYS = 730          # how much sales history the app should pass in (min ~90, ideal 365+)

# Suggested-action rules (stock decisions only; never sell expired medicine)
RETURN_WINDOW_DAYS = 90     # distributors usually stop accepting returns close to expiry
ACTIONS = {
    "expired": "EXPIRED - remove from shelf now, do not sell; dispose/return per EDA rules",
    "return": "Return to distributor or discount now",
    "discount": "Discount / promote and move to front shelf (FEFO)",
    "reorder": "Move to front shelf (FEFO) and order less next time",
    "watch": "Monitor closely",
    "ok": "Monitor",
}


def predict_rate(mean_model, X: pd.DataFrame) -> np.ndarray:
    """Units/day. The model predicts a multiplicative correction to the recent-average baseline."""
    return np.exp(mean_model.predict(X, raw_score=True) + np.log(baseline_rate(X)))


@dataclass
class ExpiryRiskModel:
    mean_model: object
    low_model: object                       # pessimistic demand (20th percentile)
    categories: dict
    horizons: list = field(default_factory=lambda: list(HORIZONS))
    trained_until: str = ""
    version: str = "1.1"
    metrics: dict = field(default_factory=dict)

    # ------------------------------------------------------------------ io
    def save(self, path):
        joblib.dump(self, path, compress=3)

    @staticmethod
    def load(path) -> "ExpiryRiskModel":
        return joblib.load(path)

    # ------------------------------------------------------------ forecast
    def forecast_curves(self, hist: History, t: int, static: pd.DataFrame):
        """Cumulative demand forecast at each trained horizon.

        Returns (mean, low): arrays [n_products, n_horizons], non-decreasing in horizon.
        """
        mean, low = [], []
        for h in self.horizons:
            X = encode_categories(build_features(hist, t, h, static), self.categories)
            m = predict_rate(self.mean_model, X) * h
            l = np.clip(self.low_model.predict(X), 0, None) * h
            mean.append(m)
            low.append(np.minimum(l, m))
        mean = np.maximum.accumulate(np.column_stack(mean), axis=1)
        low = np.maximum.accumulate(np.column_stack(low), axis=1)
        return mean, low

    def demand_until(self, curve: np.ndarray, days: np.ndarray) -> np.ndarray:
        """Interpolate cumulative demand for any number of days (one curve row per query)."""
        hs = np.array([0] + self.horizons, dtype=float)
        out = np.empty(len(days))
        for i, d in enumerate(days):
            c = np.concatenate([[0.0], curve[i]])
            if d <= hs[-1]:
                out[i] = np.interp(max(d, 0), hs, c)
            else:                           # beyond 1 year: continue at the 1-year daily rate
                out[i] = c[-1] * d / hs[-1]
        return out

    # --------------------------------------------------------------- score
    def score_batches(self, batches: pd.DataFrame, sales: pd.DataFrame,
                      products: pd.DataFrame, as_of, stock: pd.DataFrame | None = None) -> pd.DataFrame:
        """Rank batches by EGP at risk.

        batches : drug_code, batch_number, quantity, expiry_date
        sales   : drug_code, date, quantity     (daily or per-transaction history up to as_of)
        products: drug_code, category, route_group, unit, unit_price_egp (+ any name columns)
        stock   : optional, drug_code, date, on_hand (end-of-day balance on days it changed).
                  Lets the model ignore days the shelf was empty. Pass ALL the pharmacy's
                  sales (not only the scored medicines) so the store-wide trend is right.
        """
        as_of = pd.Timestamp(as_of).normalize()
        b = batches.copy()
        b["expiry_date"] = pd.to_datetime(b["expiry_date"])
        b["days_to_expiry"] = (b["expiry_date"] - as_of).dt.days
        codes = sorted(b["drug_code"].unique())

        static = products.drop_duplicates("drug_code").set_index("drug_code").reindex(codes)
        sales = sales[pd.to_datetime(sales["date"]) <= as_of]
        start = as_of - pd.Timedelta(days=HISTORY_DAYS - 1)
        if len(sales):
            start = max(start, pd.to_datetime(sales["date"]).min().normalize())
        every = sorted(sales["drug_code"].unique()) if len(sales) else codes
        store_total = daily_matrix(sales, every, start, as_of).sum(axis=0)
        smat = None if stock is None else stock_matrix(stock, codes, start, as_of)
        hist = History(daily_matrix(sales, codes, start, as_of), start, smat, store_total)
        mean_c, low_c = self.forecast_curves(hist, hist.n_days - 1, static.reset_index())

        # FEFO: within a product the earliest-expiring batch is sold first, so each
        # batch only gets the demand left over by the batches that expire before it.
        b["_p"] = pd.Index(codes).get_indexer(b["drug_code"])
        b = b.sort_values(["drug_code", "expiry_date"]).reset_index(drop=True)
        days = b["days_to_expiry"].to_numpy()
        for name, curve in (("mean", mean_c), ("low", low_c)):
            dem = self.demand_until(curve[b["_p"].to_numpy()], days)
            sold = np.zeros(len(b))
            used, prev = 0.0, None
            for i, (p, q, d) in enumerate(zip(b["_p"], b["quantity"], dem)):
                if p != prev:
                    used, prev = 0.0, p
                sold[i] = min(q, max(d - used, 0.0)) if days[i] > 0 else 0.0
                used += sold[i]
            b[f"_sold_{name}"] = sold
            if name == "mean":
                b["forecast_demand_until_expiry"] = np.round(dem, 1)

        price = static["unit_price_egp"].reindex(b["drug_code"]).to_numpy(dtype=float)
        b["predicted_unsold"] = np.round(b["quantity"] - b["_sold_mean"]).astype(int)
        b["predicted_unsold_pessimistic"] = np.round(b["quantity"] - b["_sold_low"]).astype(int)
        b["egp_at_risk"] = np.round(b["predicted_unsold"] * price, 2)
        b["egp_at_risk_pessimistic"] = np.round(b["predicted_unsold_pessimistic"] * price, 2)
        b["unsold_share"] = np.round(b["predicted_unsold"] / b["quantity"].clip(lower=1), 3)
        b["risk_level"], b["suggested_action"] = zip(*[
            _decide(d, u, up, q) for d, u, up, q in zip(
                b["days_to_expiry"], b["predicted_unsold"],
                b["predicted_unsold_pessimistic"], b["quantity"])])

        extra = [c for c in ("name_en", "name_ar") if c in static.columns]
        for c in extra:
            b[c] = static[c].reindex(b["drug_code"]).to_numpy()
        cols = (["drug_code"] + extra + ["batch_number", "quantity", "expiry_date", "days_to_expiry",
                "forecast_demand_until_expiry", "predicted_unsold", "predicted_unsold_pessimistic",
                "unsold_share", "egp_at_risk", "egp_at_risk_pessimistic", "risk_level",
                "suggested_action"])
        return b[cols].sort_values("egp_at_risk", ascending=False).reset_index(drop=True)


def _decide(days: int, unsold: int, unsold_pess: int, qty: float):
    """Rule-based recommendation. The pharmacist always makes the final decision."""
    if days <= 0:
        return "expired", ACTIONS["expired"]
    share = unsold / max(qty, 1)
    if unsold <= 0:
        if unsold_pess / max(qty, 1) >= 0.2:
            return "low", ACTIONS["watch"]          # fine on average, risky if sales slow down
        return "none", ACTIONS["ok"]
    if days <= RETURN_WINDOW_DAYS:
        return ("high" if share >= 0.2 else "medium"), ACTIONS["return"]
    if days <= 180:
        return ("high" if share >= 0.5 else "medium"), ACTIONS["discount"]
    return ("medium" if share >= 0.5 else "low"), ACTIONS["reorder"]
