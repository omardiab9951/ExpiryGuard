"""End-to-end demo: build a current batch inventory and score it.

    python -m ml.demo

The stock ledger has on-hand quantity per medicine but NOT per batch, so the
batch table here is a reconstruction for demonstration:
  * on-hand units come from the stock ledger at the last day of data;
  * they are split equally over the (up to 2) batches most recently sold for that
    medicine, using the real batch numbers / expiry dates from the sales file;
  * medicines with stock but no usable batch get a synthetic expiry date.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .data import (demand_from_stock, load_products, load_sales_batches, load_stock,
                   stock_history, stock_on_hand)
from .predict import ExpiryRiskModel

ROOT = Path(__file__).resolve().parents[1]


def build_demo_batches(st, as_of, seed=42) -> pd.DataFrame:
    on_hand = stock_on_hand(st, as_of)
    on_hand = on_hand[on_hand > 0]
    s = load_sales_batches()
    s = s[(s["Date"] <= as_of) & ~s["BatchReview"] & (s["ExpiryStatus"] == "on_or_after_sale")
          & s["ExpiryDate"].notna()]
    s = s[s["ExpiryDate"] < as_of + pd.Timedelta(days=5 * 365)]          # drop typo dates
    last = (s.groupby(["DrugCode", "BatchNumber"])
              .agg(last_sold=("Date", "max"), expiry_date=("ExpiryDate", "max")).reset_index()
              .sort_values(["DrugCode", "last_sold"], ascending=[True, False]))
    last = last.groupby("DrugCode").head(2)

    rng = np.random.default_rng(seed)
    rows = []
    groups = dict(tuple(last.groupby("DrugCode")))
    for code, qty in on_hand.items():
        g = groups.get(code)
        if g is None:
            exp = as_of + pd.Timedelta(days=int(rng.integers(60, 720)))
            rows.append((code, "SYN-" + code[-6:], qty, exp, "synthetic"))
            continue
        parts = np.full(len(g), qty // len(g))
        parts[0] += qty - parts.sum()
        for (_, r), q in zip(g.iterrows(), parts):
            if q > 0:
                rows.append((code, r["BatchNumber"], q, r["expiry_date"], "sales file"))
    return pd.DataFrame(rows, columns=["drug_code", "batch_number", "quantity", "expiry_date",
                                       "expiry_source"])


def main():
    st = load_stock()
    as_of = st["Date"].max()
    products = load_products()
    batches = build_demo_batches(st, as_of)
    model = ExpiryRiskModel.load(ROOT / "models" / "expiryguard_model.joblib")
    res = model.score_batches(batches, demand_from_stock(st), products, as_of,
                              stock=stock_history(st))
    res = res.merge(batches[["drug_code", "batch_number", "expiry_source"]],
                    on=["drug_code", "batch_number"], how="left")
    out = ROOT / "outputs"
    batches.to_csv(out / "demo_batches.csv", index=False, encoding="utf-8-sig")
    res.to_csv(out / "expiry_risk_predictions.csv", index=False, encoding="utf-8-sig")

    pd.set_option("display.width", 220); pd.set_option("display.max_colwidth", 38)
    print(f"as of {as_of.date()}: {len(res):,} batches, {res['quantity'].sum():,.0f} units on hand")
    print(res["risk_level"].value_counts().to_string())
    print(f"EGP at risk: {res['egp_at_risk'].sum():,.0f}  (pessimistic {res['egp_at_risk_pessimistic'].sum():,.0f})")
    print(res.groupby("suggested_action")["egp_at_risk"].agg(["size", "sum"]).round(0).to_string())
    show = ["name_en", "quantity", "days_to_expiry", "predicted_unsold", "egp_at_risk", "suggested_action"]
    print(res[res["days_to_expiry"] > 0][show].head(10).to_string(index=False))


if __name__ == "__main__":
    main()
