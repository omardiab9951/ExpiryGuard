"""Bulk ETL loader for ExpiryGuard's 3 CSV datasets into PostgreSQL.

Usage:
    python scripts/load_data.py --truncate
    python scripts/load_data.py --dry-run
    python scripts/load_data.py --data-dir "path/to/csvs" --truncate
"""
from __future__ import annotations

import argparse
from datetime import date, time as dt_time, timedelta
import os
from pathlib import Path
import re
import sys
import time

import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.database import SessionLocal, ensure_schema_migrations, raw_psycopg_url  # noqa: E402
from app.main import recompute_and_save_predictions  # noqa: E402
from app.predictor import predictor  # noqa: E402

DEFAULT_DATA_DIR = Path(os.getenv("DATA_DIR", str(ROOT_DIR / "data")))
SUPPLIER_RE = re.compile(r"^Pembelian \((.+)\)$")

ALLOWED_TX_GROUPS = {
    "Sale",
    "Transfer",
    "Purchase",
    "Stock count",
    "Stock count import",
    "Product data import",
    "Product master entry",
    "Return",
}
ALLOWED_MAPPING_STATUS = {"confirmed", "approximate", "unmapped"}
ALLOWED_EXPIRY_STATUS = {"on_or_after_sale", "before_sale", "missing"}


def _clean_str(val) -> str | None:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return None
    s = str(val).strip()
    return s if s and s.lower() != "nan" else None


def _opt_float(val, digits: int | None = None) -> float | None:
    if val is None or pd.isna(val):
        return None
    f = float(val)
    return round(f, digits) if digits is not None else f


def _opt_int(val) -> int | None:
    if val is None or pd.isna(val):
        return None
    return int(round(float(val)))


def _parse_time(val) -> dt_time | None:
    s = _clean_str(val)
    if not s:
        return None
    return dt_time.fromisoformat(s)


def _extract_supplier(tx_type: str | None) -> str | None:
    if not tx_type:
        return None
    m = SUPPLIER_RE.match(tx_type.strip())
    return m.group(1).strip() if m else None


def _resolve_csv(data_dir: Path, filename: str) -> Path:
    plain = data_dir / filename
    if plain.exists():
        return plain
    gz = data_dir / f"{filename}.gz"
    if gz.exists():
        return gz
    raise FileNotFoundError(f"Could not find {plain} or {gz}")


def load_csvs(data_dir: Path):
    t0 = time.perf_counter()
    print(f"Reading CSV files from: {data_dir}")
    drugs_df = pd.read_csv(_resolve_csv(data_dir, "drug_mapping.csv"), encoding="utf-8-sig")
    sales_df = pd.read_csv(_resolve_csv(data_dir, "mapped_sales.csv"), encoding="utf-8-sig", low_memory=False)
    stock_df = pd.read_csv(_resolve_csv(data_dir, "mapped_stock.csv"), encoding="utf-8-sig", low_memory=False)

    sales_df["Date_dt"] = pd.to_datetime(sales_df["Date"]).dt.date
    sales_df["Expiry_dt"] = pd.to_datetime(sales_df["ExpiryDate"], errors="coerce").dt.date
    sales_df["BatchClean"] = sales_df["BatchNumber"].map(_clean_str)

    stock_df["Date_dt"] = pd.to_datetime(stock_df["Date"]).dt.date
    stock_df["Time_str"] = stock_df["Time"].map(_clean_str).fillna("")
    stock_df = stock_df.sort_values(["Date_dt", "Time_str", "RowNumber"]).reset_index(drop=True)

    print(
        f"Loaded CSVs in {time.perf_counter() - t0:.1f}s: "
        f"medicines={len(drugs_df):,}, sales={len(sales_df):,}, stock_movements={len(stock_df):,}"
    )
    return drugs_df, sales_df, stock_df


def validate_data(drugs_df: pd.DataFrame, sales_df: pd.DataFrame, stock_df: pd.DataFrame) -> None:
    drug_codes = set(drugs_df["DrugCode"].astype(str).str.strip())
    assert len(drug_codes) == len(drugs_df), "Duplicate DrugCode found in drug_mapping.csv"

    orphan_sales = set(sales_df["DrugCode"].astype(str).str.strip()) - drug_codes
    orphan_stock = set(stock_df["DrugCode"].astype(str).str.strip()) - drug_codes
    assert not orphan_sales, f"Orphan DrugCodes in sales: {list(orphan_sales)[:5]}"
    assert not orphan_stock, f"Orphan DrugCodes in stock: {list(orphan_stock)[:5]}"

    bad_map = set(drugs_df["MappingStatus"].dropna().astype(str).str.strip()) - ALLOWED_MAPPING_STATUS
    assert not bad_map, f"Unexpected MappingStatus values: {bad_map}"

    bad_exp = set(sales_df["ExpiryStatus"].dropna().astype(str).str.strip()) - ALLOWED_EXPIRY_STATUS
    assert not bad_exp, f"Unexpected ExpiryStatus values: {bad_exp}"

    bad_tx = set(stock_df["TransactionGroup"].astype(str).str.strip()) - ALLOWED_TX_GROUPS
    assert not bad_tx, f"Unexpected TransactionGroup values: {bad_tx}"

    assert (drugs_df["UnitPrice_EGP"].fillna(0) >= 0).all(), "Negative UnitPrice_EGP found"
    assert (sales_df["Quantity"] > 0).all(), "Non-positive Quantity found in mapped_sales.csv"
    assert (stock_df["StockIn"] >= 0).all(), "Negative StockIn found in mapped_stock.csv"
    assert (stock_df["StockOut"] >= 0).all(), "Negative StockOut found in mapped_stock.csv"


def build_batches(sales_df: pd.DataFrame, stock_df: pd.DataFrame, as_of: date, seed: int = 42):
    """Collect all historical sales batches and reconstruct active on-hand quantities at as_of."""
    # 1. All distinct valid (drug_code, batch_code, expiry_date) from sales history
    valid_sales_batches = sales_df.dropna(subset=["BatchClean", "Expiry_dt"])
    batches: dict[tuple[str, str, date], dict] = {}
    for code, bcode, exp in zip(
        valid_sales_batches["DrugCode"].astype(str).str.strip(),
        valid_sales_batches["BatchClean"],
        valid_sales_batches["Expiry_dt"],
    ):
        key = (code, bcode, exp)
        if key not in batches:
            batches[key] = {"quantity": 0, "expiry_source": "sales_file"}

    # 2. Reconstruct current warehouse-summed on-hand stock at as_of (mirrors ml/demo.py)
    st_upto = stock_df[stock_df["Date_dt"] <= as_of]
    last_wh = st_upto.groupby(["DrugCode", "Warehouse"])["RemainingStock"].last()
    on_hand = last_wh.clip(lower=0).groupby(level=0).sum()
    on_hand = on_hand[on_hand > 0]

    max_exp = as_of + timedelta(days=5 * 365)
    usable = valid_sales_batches[
        (valid_sales_batches["Date_dt"] <= as_of)
        & (~valid_sales_batches["BatchReview"].astype(bool))
        & (valid_sales_batches["ExpiryStatus"] == "on_or_after_sale")
        & (valid_sales_batches["Expiry_dt"] < max_exp)
    ]
    latest_batches = (
        usable.groupby(["DrugCode", "BatchClean"], as_index=False)
        .agg(last_sold=("Date_dt", "max"), expiry_date=("Expiry_dt", "max"))
        .sort_values(["DrugCode", "last_sold"], ascending=[True, False])
        .groupby("DrugCode")
        .head(2)
    )
    groups = {code: grp for code, grp in latest_batches.groupby("DrugCode")}

    rng = np.random.default_rng(seed)
    active_count = 0
    synthetic_count = 0
    for code, qty_val in on_hand.items():
        code_str = str(code).strip()
        qty = int(round(float(qty_val)))
        if qty <= 0:
            continue
        grp = groups.get(code)
        if grp is None or grp.empty:
            exp = as_of + timedelta(days=int(rng.integers(60, 720)))
            bcode = "SYN-" + code_str[-6:]
            while (code_str, bcode, exp) in batches:
                exp += timedelta(days=1)
            batches[(code_str, bcode, exp)] = {"quantity": qty, "expiry_source": "synthetic"}
            active_count += 1
            synthetic_count += 1
            continue

        n = len(grp)
        parts = [qty // n] * n
        parts[0] += qty - sum(parts)
        for (_, row), part_qty in zip(grp.iterrows(), parts):
            if part_qty > 0:
                key = (code_str, str(row["BatchClean"]), row["expiry_date"])
                batches[key] = {"quantity": int(part_qty), "expiry_source": "sales_file"}
                active_count += 1

    print(
        f"Batches prepared: {len(batches):,} total "
        f"({active_count:,} active with stock on hand at {as_of}, {synthetic_count:,} synthetic)"
    )
    return batches, int(on_hand.sum())


def run_dry_run(drugs_df: pd.DataFrame, sales_df: pd.DataFrame, stock_df: pd.DataFrame):
    from types import SimpleNamespace

    as_of = stock_df["Date_dt"].max()
    warehouses = sorted(stock_df["Warehouse"].astype(str).str.strip().unique())
    suppliers = sorted(
        {
            s
            for tx in stock_df["TransactionType"].dropna().unique()
            if (s := _extract_supplier(str(tx))) is not None
        }
    )
    batches, total_units = build_batches(sales_df, stock_df, as_of)

    print(f"Dry-run metadata: warehouses={warehouses}, suppliers={len(suppliers)}, active_units={total_units:,}")

    # Build in-memory records matching what app/main.py passes to predictor.score_batches()
    med_by_code = {}
    for idx, row in drugs_df.iterrows():
        code = str(row["DrugCode"]).strip()
        med_by_code[code] = SimpleNamespace(
            id=idx + 1,
            drug_code=code,
            name_en=_clean_str(row["DrugName_EN"]) or _clean_str(row["DrugName_ID"]) or code,
            name_ar=_clean_str(row["DrugName_AR"]),
            category=_clean_str(row["Category"]),
            route_group=_clean_str(row["route_group"]),
            unit=_clean_str(row["Unit_ID"]),
            unit_price=round(float(row["UnitPrice_EGP"]), 2),
        )

    batch_rows = []
    for bid, ((code, bcode, exp), info) in enumerate(batches.items(), start=1):
        if info["quantity"] > 0:
            m = med_by_code[code]
            batch_rows.append(
                (
                    SimpleNamespace(
                        id=bid,
                        medicine_id=m.id,
                        batch_code=bcode,
                        quantity=info["quantity"],
                        expiry_date=exp,
                    ),
                    m,
                )
            )

    since = as_of - timedelta(days=729)
    daily_sales = (
        sales_df[(sales_df["Date_dt"] >= since) & (sales_df["Date_dt"] <= as_of)]
        .assign(drug_code=lambda df: df["DrugCode"].astype(str).str.strip())
        .groupby(["drug_code", "Date_dt"], as_index=False)["Quantity"]
        .sum()
    )
    sales_rows = [
        (med_by_code[code].id, dt_val, float(qty))
        for code, dt_val, qty in zip(daily_sales["drug_code"], daily_sales["Date_dt"], daily_sales["Quantity"])
    ]

    wh_id_map = {name: i + 1 for i, name in enumerate(warehouses)}
    st_prep = stock_df.assign(
        drug_code=lambda df: df["DrugCode"].astype(str).str.strip(),
        wh_clean=lambda df: df["Warehouse"].astype(str).str.strip(),
    )
    opening = (
        st_prep[st_prep["Date_dt"] < since]
        .groupby(["drug_code", "wh_clean"], as_index=False)
        .last()[["drug_code", "wh_clean", "Date_dt", "RemainingStock"]]
    )
    window_eod = (
        st_prep[(st_prep["Date_dt"] >= since) & (st_prep["Date_dt"] <= as_of)]
        .groupby(["drug_code", "wh_clean", "Date_dt"], as_index=False)
        .last()[["drug_code", "wh_clean", "Date_dt", "RemainingStock"]]
    )
    eod_combined = pd.concat([opening, window_eod], ignore_index=True)
    stock_eod_rows = [
        (med_by_code[code].id, wh_id_map[wh], dt_val, int(rem))
        for code, wh, dt_val, rem in zip(
            eod_combined["drug_code"],
            eod_combined["wh_clean"],
            eod_combined["Date_dt"],
            eod_combined["RemainingStock"],
        )
    ]

    t1 = time.perf_counter()
    preds = predictor.score_batches(batch_rows, sales_rows, as_of=as_of, stock_eod_rows=stock_eod_rows)
    elapsed = time.perf_counter() - t1

    allowed_risks = {"expired", "high", "medium", "low", "none"}
    assert len(preds) == len(batch_rows), f"Expected {len(batch_rows)} predictions, got {len(preds)}"
    assert all(p["risk_level"] in allowed_risks for p in preds), "Unexpected risk_level value"

    total_egp_risk = sum(p["egp_at_risk"] for p in preds)
    at_risk_count = sum(1 for p in preds if p["predicted_unsold"] > 0)
    print(
        f"ML scoring ({predictor.source} v{predictor.version}) finished in {elapsed:.2f}s: "
        f"scored={len(preds):,} active batches, at_risk={at_risk_count:,}, "
        f"total_egp_at_risk={total_egp_risk:,.2f} EGP"
    )
    for p in preds[:5]:
        print(
            f"  - {p['medicine']} [{p['batch_code']}]: {p['days_to_expiry']}d, "
            f"unsold={p['predicted_unsold']}/{p['quantity']}, "
            f"risk={p['risk_level']} ({p['egp_at_risk']:,.2f} EGP)"
        )
    print("DRY RUN PASSED")


def run_db_load(
    drugs_df: pd.DataFrame,
    sales_df: pd.DataFrame,
    stock_df: pd.DataFrame,
    truncate: bool,
    skip_predictions: bool,
):
    import psycopg

    dsn = raw_psycopg_url()
    schema_sql = (ROOT_DIR / "sql" / "schema.sql").read_text(encoding="utf-8")
    as_of = stock_df["Date_dt"].max()
    batches, _ = build_batches(sales_df, stock_df, as_of)

    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            if truncate:
                print("Dropping and recreating tables...")
                cur.execute(
                    "DROP TABLE IF EXISTS predictions, stock_movements, sales, batches, suppliers, "
                    "warehouses, medicines CASCADE;"
                )
            cur.execute(schema_sql)
            if not truncate:
                conn.commit()
                ensure_schema_migrations()
                existing_sales = cur.execute("SELECT COUNT(*) FROM sales").fetchone()[0]
                existing_stock = cur.execute("SELECT COUNT(*) FROM stock_movements").fetchone()[0]
                if existing_sales > 0 or existing_stock > 0:
                    raise RuntimeError(
                        "Database already contains sales or stock_movements rows. "
                        "Re-run with --truncate for a clean reload."
                    )

            # 1. medicines
            med_rows = [
                (
                    _clean_str(r["DrugCode"]),
                    _clean_str(r["DrugName_EN"]) or _clean_str(r["DrugName_ID"]) or _clean_str(r["DrugCode"]),
                    _clean_str(r["DrugName_AR"]),
                    _clean_str(r["DrugName_ID"]),
                    _clean_str(r["ActiveIngredient"]),
                    _clean_str(r["ingredient_found"]),
                    _clean_str(r["Manufacturer_EG"]),
                    _clean_str(r["Category"]),
                    _clean_str(r["Unit_ID"]),
                    _clean_str(r["route_group"]),
                    _clean_str(r["Route_EG"]),
                    _opt_float(r["strength_mg"], 4),
                    round(float(r["UnitPrice_EGP"]), 2),
                    _opt_float(r["UnitPrice_IDR"], 2),
                    _clean_str(r["MappingStatus"]),
                    _clean_str(r["StatusReason"]),
                )
                for _, r in drugs_df.iterrows()
            ]
            cur.executemany(
                """
                INSERT INTO medicines (
                    drug_code, name_en, name_ar, name_source_id, active_ingredient,
                    ingredient_found, manufacturer, category, unit, route_group,
                    route_eg, strength_mg, unit_price, unit_price_idr, mapping_status, status_reason
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (drug_code) DO NOTHING;
                """,
                med_rows,
            )
            med_id_by_code = {
                code: mid for mid, code in cur.execute("SELECT id, drug_code FROM medicines WHERE drug_code IS NOT NULL")
            }

            # 3. warehouses & suppliers
            wh_names = sorted(stock_df["Warehouse"].astype(str).str.strip().unique())
            cur.executemany(
                "INSERT INTO warehouses (name) VALUES (%s) ON CONFLICT (name) DO NOTHING;",
                [(w,) for w in wh_names],
            )
            wh_id_by_name = {name: wid for wid, name in cur.execute("SELECT id, name FROM warehouses")}

            supplier_codes = sorted(
                {
                    s
                    for tx in stock_df["TransactionType"].dropna().unique()
                    if (s := _extract_supplier(str(tx))) is not None
                }
            )
            cur.executemany(
                "INSERT INTO suppliers (code, name) VALUES (%s, %s) ON CONFLICT (code) DO NOTHING;",
                [(s, s) for s in supplier_codes],
            )
            sup_id_by_code = {code: sid for sid, code in cur.execute("SELECT id, code FROM suppliers")}

            # 4. batches
            batch_insert = [
                (med_id_by_code[code], bcode, exp, info["quantity"], 0.0, info["expiry_source"])
                for (code, bcode, exp), info in batches.items()
            ]
            with cur.copy(
                "COPY batches (medicine_id, batch_code, expiry_date, quantity, purchase_price, expiry_source) FROM STDIN"
            ) as copy:
                for row in batch_insert:
                    copy.write_row(row)
            batch_id_by_key = {
                (mid, bcode, exp): bid
                for bid, mid, bcode, exp in cur.execute("SELECT id, medicine_id, batch_code, expiry_date FROM batches")
            }

            # 5. sales (618k rows via streaming COPY)
            t_sales = time.perf_counter()
            sales_cols = (
                "source_row_number, invoice_number, medicine_id, batch_id, sale_date, sale_time, "
                "quantity, unit, unit_price_egp, total_price_egp, unit_price_idr, total_price_idr, "
                "days_to_expiry_at_sale, expiry_status, category_review, batch_review, price_review"
            )
            with cur.copy(f"COPY sales ({sales_cols}) FROM STDIN") as copy:
                for (
                    row_num,
                    inv,
                    code,
                    bcode,
                    exp,
                    sdate,
                    stime,
                    qty,
                    unit,
                    up_egp,
                    tp_egp,
                    up_idr,
                    tp_idr,
                    dte,
                    exp_st,
                    cat_rev,
                    batch_rev,
                    price_rev,
                ) in zip(
                    sales_df["RowNumber"],
                    sales_df["InvoiceNumber"],
                    sales_df["DrugCode"],
                    sales_df["BatchClean"],
                    sales_df["Expiry_dt"],
                    sales_df["Date_dt"],
                    sales_df["Time"],
                    sales_df["Quantity"],
                    sales_df["Unit"],
                    sales_df["UnitPrice_EGP"],
                    sales_df["TotalPrice_EGP"],
                    sales_df["UnitPrice_IDR"],
                    sales_df["TotalPrice_IDR"],
                    sales_df["DaysToExpiryAtSale"],
                    sales_df["ExpiryStatus"],
                    sales_df["CategoryReview"],
                    sales_df["BatchReview"],
                    sales_df["PriceReview"],
                ):
                    mid = med_id_by_code[str(code).strip()]
                    bid = batch_id_by_key.get((mid, bcode, exp)) if bcode and pd.notna(exp) else None
                    copy.write_row(
                        (
                            int(row_num),
                            _clean_str(inv),
                            mid,
                            bid,
                            sdate,
                            _parse_time(stime),
                            round(float(qty), 2),
                            _clean_str(unit),
                            _opt_float(up_egp, 2),
                            _opt_float(tp_egp, 2),
                            _opt_float(up_idr, 2),
                            _opt_float(tp_idr, 2),
                            _opt_int(dte),
                            _clean_str(exp_st),
                            bool(cat_rev),
                            bool(batch_rev),
                            bool(price_rev),
                        )
                    )
            print(f"Copied {len(sales_df):,} sales rows in {time.perf_counter() - t_sales:.1f}s")

            # 6. stock_movements (766k rows via streaming COPY)
            t_stock = time.perf_counter()
            stock_cols = (
                "source_row_number, movement_date, movement_time, warehouse_id, supplier_id, medicine_id, "
                "document_number, transaction_type, transaction_group, drug_type, stock_status, unit, "
                "initial_stock, stock_in, stock_out, remaining_stock, category_review, negative_stock, balance_valid"
            )
            with cur.copy(f"COPY stock_movements ({stock_cols}) FROM STDIN") as copy:
                for (
                    row_num,
                    mdate,
                    mtime,
                    wh,
                    tx_type,
                    code,
                    doc,
                    tx_group,
                    dtype,
                    st_status,
                    unit,
                    init_st,
                    st_in,
                    st_out,
                    rem_st,
                    cat_rev,
                    neg_st,
                    bal_val,
                ) in zip(
                    stock_df["RowNumber"],
                    stock_df["Date_dt"],
                    stock_df["Time"],
                    stock_df["Warehouse"],
                    stock_df["TransactionType"],
                    stock_df["DrugCode"],
                    stock_df["DocumentNumber"],
                    stock_df["TransactionGroup"],
                    stock_df["DrugType"],
                    stock_df["Status"],
                    stock_df["Unit"],
                    stock_df["InitialStock"],
                    stock_df["StockIn"],
                    stock_df["StockOut"],
                    stock_df["RemainingStock"],
                    stock_df["CategoryReview"],
                    stock_df["NegativeStock"],
                    stock_df["BalanceValid"],
                ):
                    sup_code = _extract_supplier(str(tx_type))
                    copy.write_row(
                        (
                            int(row_num),
                            mdate,
                            _parse_time(mtime),
                            wh_id_by_name[str(wh).strip()],
                            sup_id_by_code.get(sup_code) if sup_code else None,
                            med_id_by_code[str(code).strip()],
                            _clean_str(doc),
                            str(tx_type).strip(),
                            str(tx_group).strip(),
                            _clean_str(dtype),
                            _clean_str(st_status),
                            _clean_str(unit),
                            int(round(float(init_st))),
                            int(round(float(st_in))),
                            int(round(float(st_out))),
                            int(round(float(rem_st))),
                            bool(cat_rev),
                            bool(neg_st),
                            bool(bal_val),
                        )
                    )
            print(f"Copied {len(stock_df):,} stock_movements rows in {time.perf_counter() - t_stock:.1f}s")

        conn.commit()

    # 7. Populate predictions via SQLAlchemy + trained LightGBM model
    if not skip_predictions:
        with SessionLocal() as db:
            preds = recompute_and_save_predictions(db, as_of=as_of)
            print(f"Computed and stored {len(preds):,} predictions as of {as_of}")

    # Verification counts
    with psycopg.connect(dsn) as conn:
        tables = [
            "medicines",
            "warehouses",
            "suppliers",
            "batches",
            "sales",
            "stock_movements",
            "predictions",
        ]
        print("\nPostgreSQL table counts:")
        for tbl in tables:
            cnt = conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
            print(f"  {tbl:<24} {cnt:>10,}")


def main():
    parser = argparse.ArgumentParser(description="Load ExpiryGuard CSV datasets into PostgreSQL")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR, help="Directory with the 3 CSV files")
    parser.add_argument("--truncate", action="store_true", help="Truncate tables before loading")
    parser.add_argument("--skip-predictions", action="store_true", help="Skip initial ML batch scoring")
    parser.add_argument("--dry-run", action="store_true", help="Validate CSVs and test ML scoring without DB writes")
    args = parser.parse_args()

    drugs_df, sales_df, stock_df = load_csvs(args.data_dir)
    validate_data(drugs_df, sales_df, stock_df)

    if args.dry_run:
        run_dry_run(drugs_df, sales_df, stock_df)
    else:
        run_db_load(drugs_df, sales_df, stock_df, args.truncate, args.skip_predictions)


if __name__ == "__main__":
    main()
