"""Train + evaluate the ExpiryGuard demand model.

    python -m ml.train            # evaluate on a time-based hold-out, then fit final model

Design
------
One global LightGBM model for all medicines. Each training row is
(medicine, origin date, horizon h) and the target is the average daily units
sold over the next h days. Predicting several horizons lets us read off the
demand "until the expiry date" for any batch.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

from .data import demand_from_stock, load_products, load_stock, stock_history, stock_on_hand
from .features import (CAT_COLS, HORIZONS, History, baseline_rate, build_features, daily_matrix,
                       encode_categories, stock_matrix)
from .predict import ExpiryRiskModel, predict_rate

ROOT = Path(__file__).resolve().parents[1]
ORIGIN_STEP = 14                    # one training snapshot every 2 weeks
MIN_HISTORY = 90                    # days of history before the first snapshot
TEST_START = "2024-12-31"           # snapshots from here on are the hold-out
SEED = 42

PARAMS = dict(n_estimators=600, learning_rate=0.04, num_leaves=63, min_child_samples=50,
              subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0,
              random_state=SEED, verbose=-1, n_jobs=-1)


def make_dataset(hist: History, static: pd.DataFrame, born: np.ndarray, t_from: int, t_to: int,
                 label_end: int):
    """Stack features for every origin in [t_from, t_to] whose label window ends <= label_end."""
    Xs, ys, meta = [], [], []
    for t in range(t_from, t_to + 1, ORIGIN_STEP):
        alive = born <= t                               # product already exists in the pharmacy
        for h in HORIZONS:
            if t + h > label_end:
                continue
            X = build_features(hist, t, h, static)[alive]
            y = hist.future_sum(t, h)[alive]
            Xs.append(X)
            ys.append(y / h)
            meta.append(pd.DataFrame({"p": np.flatnonzero(alive), "t": t, "h": h, "demand": y}))
    return pd.concat(Xs, ignore_index=True), np.concatenate(ys), pd.concat(meta, ignore_index=True)


def fit_models(X, y):
    # start from the recent-average baseline and let the trees learn how to correct it
    mean = lgb.LGBMRegressor(objective="tweedie", tweedie_variance_power=1.2, **PARAMS).fit(
        X, y, init_score=np.log(baseline_rate(X)))
    low = lgb.LGBMRegressor(objective="quantile", alpha=0.2, **PARAMS).fit(X, y)
    return mean, low


def wape(y, p):
    return float(np.abs(y - p).sum() / max(y.sum(), 1e-9))


def forecast_metrics(meta: pd.DataFrame, preds: dict) -> pd.DataFrame:
    rows = []
    for h, g in meta.groupby("h"):
        for name, p in preds.items():
            pp = p[g.index]
            rows.append({"horizon_days": h, "model": name, "n": len(g),
                         "WAPE": wape(g["demand"].to_numpy(), pp),
                         "MAE_units": float(np.abs(g["demand"] - pp).mean()),
                         "bias_pct": float((pp.sum() - g["demand"].sum()) / g["demand"].sum() * 100)})
    return pd.DataFrame(rows)


def risk_metrics(meta, preds, on_hand_by_t, price) -> pd.DataFrame:
    """Downstream check: treat the stock on hand at each snapshot as one batch that
    expires h days later. Did we correctly predict how much would stay unsold?"""
    rows = []
    m = meta.copy()
    m["stock"] = [on_hand_by_t[t][p] for t, p in zip(m["t"], m["p"])]
    m["price"] = price[m["p"].to_numpy()]
    m = m[m["stock"] > 0]
    actual = np.clip(m["stock"] - m["demand"], 0, None)
    flag_true = actual / m["stock"] >= 0.2                    # "at risk" = >=20% left unsold
    for h in (60, 90, 180, 365):
        k = (m["h"] == h).to_numpy()
        for name, p in preds.items():
            pred = np.clip(m["stock"].to_numpy() - p[m.index], 0, None)
            flag = pred / m["stock"].to_numpy() >= 0.2
            a, f, ft = actual[k].to_numpy(), flag[k], flag_true[k].to_numpy()
            tp = (f & ft).sum()
            prec, rec = tp / max(f.sum(), 1), tp / max(ft.sum(), 1)
            rows.append({"days_to_expiry": h, "model": name, "n_batches": int(k.sum()),
                         "share_truly_at_risk": float(ft.mean()),
                         "precision": float(prec), "recall": float(rec),
                         "F1": float(2 * prec * rec / max(prec + rec, 1e-9)),
                         "unsold_units_WAPE": wape(a, pred[k]),
                         "EGP_at_risk_actual": float((a * m["price"][k]).sum()),
                         "EGP_at_risk_predicted": float((pred[k] * m["price"][k]).sum())})
    return pd.DataFrame(rows)


def main():
    t0 = time.time()
    products = load_products()
    st = load_stock()
    demand = demand_from_stock(st)
    codes = products["drug_code"].tolist()
    start, end = st["Date"].min(), st["Date"].max()
    hist = History(daily_matrix(demand, codes, start, end), start,
                   stock_matrix(stock_history(st), codes, start, end))
    static = products[["drug_code"] + CAT_COLS + ["unit_price_egp"]]
    categories = {c: sorted(static[c].dropna().unique().tolist()) for c in CAT_COLS}

    # day index at which each product first appears in the stock ledger
    first_seen = st.groupby("DrugCode")["Date"].min().reindex(codes)
    born = ((first_seen - start).dt.days).fillna(10**9).to_numpy()

    T = hist.n_days - 1
    t_test = (pd.Timestamp(TEST_START) - start).days
    print(f"data {start.date()}..{end.date()}  products={len(codes)}  loaded in {time.time()-t0:.0f}s")

    # ---------------------------------------------------------------- 1. evaluate
    Xtr, ytr, mtr = make_dataset(hist, static, born, MIN_HISTORY, t_test - 1, label_end=t_test)
    Xte, yte, mte = make_dataset(hist, static, born, t_test, T, label_end=T)
    Xtr, Xte = encode_categories(Xtr, categories), encode_categories(Xte, categories)
    print(f"train rows={len(Xtr):,} (labels end <= {TEST_START})   test rows={len(Xte):,}")
    mean, low = fit_models(Xtr, ytr)

    h = mte["h"].to_numpy()
    preds = {
        "ExpiryGuard (LightGBM)": predict_rate(mean, Xte) * h,
        "baseline: last-28-day rate": Xte["rate_28"].to_numpy() * h,
        "baseline: last-91-day rate": Xte["rate_91"].to_numpy() * h,
        "baseline: last-364-day rate": Xte["rate_364"].to_numpy() * h,
        "baseline: same window last year": Xte["rate_same_window_last_year"].fillna(Xte["rate_91"]).to_numpy() * h,
    }
    fm = forecast_metrics(mte, preds)
    low_pred = np.clip(low.predict(Xte), 0, None) * h
    coverage = float((mte["demand"].to_numpy() >= low_pred).mean())

    on_hand_by_t = {}
    for t in sorted(mte["t"].unique()):
        on_hand_by_t[t] = stock_on_hand(st, start + pd.Timedelta(days=int(t))).reindex(codes).fillna(0).to_numpy()
    rm = risk_metrics(mte, preds, on_hand_by_t, products["unit_price_egp"].to_numpy())

    imp = pd.DataFrame({"feature": Xtr.columns,
                        "gain_pct": mean.booster_.feature_importance("gain")})
    imp["gain_pct"] = (imp["gain_pct"] / imp["gain_pct"].sum() * 100).round(2)
    imp = imp.sort_values("gain_pct", ascending=False)

    out = ROOT / "outputs"
    fm.round(4).to_csv(out / "forecast_metrics.csv", index=False)
    rm.round(4).to_csv(out / "risk_metrics.csv", index=False)
    imp.to_csv(out / "feature_importance.csv", index=False)
    pd.set_option("display.width", 200)
    print("\nFORECAST ACCURACY on hold-out (lower WAPE is better)\n", fm.round(3).to_string(index=False))
    print(f"\npessimistic (P20) forecast: actual demand >= it in {coverage:.1%} of cases (target 80%)")
    print("\nEXPIRY-RISK BACKTEST on hold-out\n", rm.round(3).to_string(index=False))
    print("\nTOP FEATURES\n", imp.head(10).to_string(index=False))

    # ---------------------------------------------------------------- 2. final model
    Xall, yall, _ = make_dataset(hist, static, born, MIN_HISTORY, T, label_end=T)
    mean_f, low_f = fit_models(encode_categories(Xall, categories), yall)
    metrics = {
        "test_start": TEST_START, "train_rows": len(Xtr), "test_rows": len(Xte),
        "final_train_rows": len(Xall), "p20_coverage": coverage,
        "forecast": fm.round(4).to_dict("records"), "risk": rm.round(4).to_dict("records"),
    }
    model = ExpiryRiskModel(mean_f, low_f, categories, list(HORIZONS),
                            trained_until=str(end.date()), metrics=metrics)
    model.save(ROOT / "models" / "expiryguard_model.joblib")
    (ROOT / "models" / "metrics.json").write_text(json.dumps(metrics, indent=2))
    print(f"\nsaved models/expiryguard_model.joblib  (final fit on {len(Xall):,} rows)  total {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
