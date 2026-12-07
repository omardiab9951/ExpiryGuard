"""Load the data team's mapped files into the simple shapes the ML code needs."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def load_products(data_dir=DATA_DIR) -> pd.DataFrame:
    m = pd.read_csv(Path(data_dir) / "drug_mapping.csv", encoding="utf-8-sig")
    return m.rename(columns={
        "DrugCode": "drug_code", "Category": "category", "Unit_ID": "unit",
        "UnitPrice_EGP": "unit_price_egp", "DrugName_EN": "name_en",
        "DrugName_AR": "name_ar", "MappingStatus": "mapping_status",
    })[["drug_code", "name_en", "name_ar", "category", "route_group", "unit",
        "unit_price_egp", "mapping_status"]]


def load_stock(data_dir=DATA_DIR) -> pd.DataFrame:
    cols = ["RowNumber", "Date", "Time", "Warehouse", "TransactionGroup", "DrugCode",
            "InitialStock", "StockIn", "StockOut", "RemainingStock"]
    st = pd.read_csv(Path(data_dir) / "mapped_stock.csv", usecols=cols, encoding="utf-8-sig")
    st["Date"] = pd.to_datetime(st["Date"])
    return st.sort_values(["Date", "Time", "RowNumber"]).reset_index(drop=True)


def demand_from_stock(st: pd.DataFrame) -> pd.DataFrame:
    """Daily units sold per product.

    We take sales from the stock ledger (TransactionGroup == 'Sale') rather than
    mapped_sales.csv because it is in the same unit as the on-hand balance and
    includes the sale rows the sales file dropped during cleaning.
    """
    s = st[st["TransactionGroup"] == "Sale"]
    d = s.groupby(["DrugCode", "Date"], as_index=False)["StockOut"].sum()
    return d.rename(columns={"DrugCode": "drug_code", "Date": "date", "StockOut": "quantity"})


def stock_on_hand(st: pd.DataFrame, as_of) -> pd.Series:
    """Units on hand per product (all warehouses) at end of day `as_of`."""
    x = st[st["Date"] <= pd.Timestamp(as_of)]
    last = x.groupby(["DrugCode", "Warehouse"])["RemainingStock"].last()
    return last.clip(lower=0).groupby(level=0).sum().rename("on_hand")


def stock_history(st: pd.DataFrame) -> pd.DataFrame:
    """End-of-day units on hand per product (all warehouses), one row per day it changed."""
    days = pd.date_range(st["Date"].min(), st["Date"].max(), freq="D")
    total = None
    for _, g in st.groupby("Warehouse"):
        pv = g.pivot_table(index="DrugCode", columns="Date", values="RemainingStock", aggfunc="last")
        pv = pv.reindex(columns=days)
        opening = g.groupby("DrugCode")["InitialStock"].first()      # balance before first record
        pv = pv.ffill(axis=1).apply(lambda col: col.fillna(opening)).clip(lower=0)
        total = pv if total is None else total.add(pv, fill_value=0)
    changed = total.ne(total.shift(axis=1))
    long = total.where(changed).stack().rename("on_hand").reset_index()
    long.columns = ["drug_code", "date", "on_hand"]
    return long


def load_sales_batches(data_dir=DATA_DIR) -> pd.DataFrame:
    cols = ["Date", "DrugCode", "BatchNumber", "ExpiryDate", "Quantity", "BatchReview", "ExpiryStatus"]
    s = pd.read_csv(Path(data_dir) / "mapped_sales.csv", usecols=cols, encoding="utf-8-sig")
    s["Date"] = pd.to_datetime(s["Date"])
    s["ExpiryDate"] = pd.to_datetime(s["ExpiryDate"], errors="coerce")
    return s
