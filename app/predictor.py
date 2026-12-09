"""Loads the trained ExpiryRiskModel artifact; falls back cleanly if unavailable."""
from datetime import date, timedelta
import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
HISTORY_DAYS = 730


def _resolve_model_path() -> Path:
    default_path = ROOT_DIR / "models" / "expiryguard_model.joblib"
    raw = os.getenv("MODEL_PATH")
    if not raw:
        return default_path
    candidate = Path(raw)
    if not candidate.is_absolute() and not candidate.exists() and (ROOT_DIR / candidate).exists():
        return ROOT_DIR / candidate
    return candidate


def _build_stock_df(stock_eod_rows, codes: list[str], sales_df, as_of: date):
    """Aggregate multi-warehouse end-of-day stock into the changed-day DataFrame ml/predict.py expects."""
    import pandas as pd

    if not stock_eod_rows:
        return None
    as_of_ts = pd.Timestamp(as_of).normalize()
    start = as_of_ts - pd.Timedelta(days=HISTORY_DAYS - 1)
    if len(sales_df):
        start = max(start, pd.to_datetime(sales_df["date"]).min().normalize())
    days = pd.date_range(start, as_of_ts, freq="D")

    raw = pd.DataFrame(
        [
            {
                "drug_code": str(med_id),
                "warehouse_id": wh_id,
                "date": pd.Timestamp(mv_date).normalize(),
                "on_hand": float(rem),
            }
            for med_id, wh_id, mv_date, rem in stock_eod_rows
        ]
    )
    raw = raw[(raw["date"] <= days[-1]) & raw["drug_code"].isin(codes)]
    if raw.empty:
        return None
    # Sort chronologically before clipping pre-window opening balances to days[0] so aggfunc="last" is exact.
    raw = raw.sort_values("date")
    raw["date"] = raw["date"].clip(lower=days[0])

    total = None
    for _, grp in raw.groupby("warehouse_id", sort=False):
        pv = grp.pivot_table(index="drug_code", columns="date", values="on_hand", aggfunc="last")
        pv = pv.reindex(index=codes, columns=days).ffill(axis=1).fillna(0.0).clip(lower=0.0)
        total = pv if total is None else total.add(pv, fill_value=0.0)
    if total is None:
        return None

    changed = total.ne(total.shift(axis=1))
    long = total.where(changed).stack().rename("on_hand").reset_index()
    long.columns = ["drug_code", "date", "on_hand"]
    return long if len(long) else None


class DemandPredictor:
    """Thin serving adapter over ml.predict.ExpiryRiskModel with a safe fallback."""

    def __init__(self):
        self.path = _resolve_model_path()
        self.model = None
        self.load_error = None
        if self.path.exists():
            try:
                from ml.predict import ExpiryRiskModel

                self.model = ExpiryRiskModel.load(self.path)
            except Exception as exc:  # keep the API available if an artifact or dep is missing
                self.load_error = str(exc)
        else:
            self.load_error = f"Model file not found: {self.path}"

    @property
    def source(self) -> str:
        return "trained_model" if self.model is not None else "historical_average_fallback"

    @property
    def version(self) -> str | None:
        return getattr(self.model, "version", None) if self.model is not None else None

    def predict_daily_demand(self, sales_7d: int, sales_30d: int, quantity: int, days_to_expiry: int) -> float:
        """Backward-compatible single-batch daily demand estimate (fallback rate)."""
        return max(0.0, sales_30d / 30.0)

    def score_batches(
        self,
        batch_rows,
        sales_rows,
        as_of: date | None = None,
        stock_eod_rows=None,
    ) -> list[dict]:
        """Score active (Batch, Medicine) pairs using ExpiryRiskModel or FEFO fallback."""
        if not batch_rows:
            return []
        as_of = as_of or date.today()

        if self.model is not None and hasattr(self.model, "score_batches"):
            results = self._score_with_model(batch_rows, sales_rows, as_of, stock_eod_rows)
        else:
            results = self._score_fallback(batch_rows, sales_rows, as_of)

        results.sort(key=lambda x: (0 if x["days_to_expiry"] <= 0 else 1, -x["egp_at_risk"]))
        return results

    def _score_with_model(self, batch_rows, sales_rows, as_of: date, stock_eod_rows=None) -> list[dict]:
        import pandas as pd

        by_id = {str(b.id): (b, m) for b, m in batch_rows}
        batches_df = pd.DataFrame([
            {
                "drug_code": str(m.id),
                "batch_number": str(b.id),  # unambiguous 1-to-1 key even if batch_code repeats
                "quantity": int(b.quantity),
                "expiry_date": b.expiry_date,
            }
            for b, m in batch_rows
        ])
        sales_df = pd.DataFrame(
            [
                {"drug_code": str(med_id), "date": sale_date, "quantity": float(qty)}
                for med_id, sale_date, qty in sales_rows
            ],
            columns=["drug_code", "date", "quantity"],
        )

        seen_meds = {}
        for _, m in batch_rows:
            if m.id not in seen_meds:
                seen_meds[m.id] = {
                    "drug_code": str(m.id),
                    "category": getattr(m, "category", None),
                    "route_group": getattr(m, "route_group", None),
                    "unit": getattr(m, "unit", None),
                    "unit_price_egp": float(m.unit_price),
                    "name_en": m.name_en,
                    "name_ar": m.name_ar,
                }
        products_df = pd.DataFrame(list(seen_meds.values()))

        codes = sorted(batches_df["drug_code"].unique())
        stock_df = _build_stock_df(stock_eod_rows, codes, sales_df, as_of)

        scored = self.model.score_batches(batches_df, sales_df, products_df, as_of=as_of, stock=stock_df)
        results = []
        for row in scored.to_dict("records"):
            b, m = by_id[str(row["batch_number"])]
            days = int(row["days_to_expiry"])
            forecast = max(0.0, float(row["forecast_demand_until_expiry"]))
            daily = 0.0 if days <= 0 else round(forecast / days, 3)
            unsold = max(0, min(int(b.quantity), int(row["predicted_unsold"])))
            unsold_pess = max(0, min(int(b.quantity), int(row["predicted_unsold_pessimistic"])))
            results.append({
                "batch_id": b.id,
                "medicine_id": m.id,
                "medicine": m.name_en,
                "medicine_ar": m.name_ar,
                "batch_code": b.batch_code,
                "quantity": int(b.quantity),
                "days_to_expiry": days,
                "predicted_daily_demand": daily,
                "forecast_demand_until_expiry": round(forecast, 1),
                "predicted_unsold": unsold,
                "predicted_unsold_pessimistic": unsold_pess,
                "egp_at_risk": round(float(row["egp_at_risk"]), 2),
                "egp_at_risk_pessimistic": round(float(row["egp_at_risk_pessimistic"]), 2),
                "risk_level": str(row["risk_level"]),
                "suggested_action": str(row["suggested_action"]),
                "model_source": self.source,
            })
        return results

    def _score_fallback(self, batch_rows, sales_rows, as_of: date) -> list[dict]:
        since = as_of - timedelta(days=29)
        sales_30_by_med: dict[int, float] = {}
        for med_id, sale_date, qty in sales_rows:
            if since <= sale_date <= as_of:
                sales_30_by_med[med_id] = sales_30_by_med.get(med_id, 0.0) + float(qty)

        ordered = sorted(batch_rows, key=lambda pair: (pair[1].id, pair[0].expiry_date, pair[0].id))
        used_by_med: dict[int, float] = {}
        results = []
        for b, m in ordered:
            days = (b.expiry_date - as_of).days
            qty = int(b.quantity)
            price = float(m.unit_price)
            if days <= 0:  # expired or expiring today: quarantine; never suggest selling it
                daily = 0.0
                forecast = 0.0
                unsold = qty
                risk_level = "expired"
                action = "Quarantine and follow disposal policy"
            else:
                daily = max(0.0, sales_30_by_med.get(m.id, 0.0) / 30.0)
                forecast = daily * days
                used = used_by_med.get(m.id, 0.0)
                sold = min(float(qty), max(forecast - used, 0.0))
                used_by_med[m.id] = used + sold
                unsold = max(0, min(qty, int(round(qty - sold))))
                share = unsold / max(qty, 1)
                if unsold == 0:
                    risk_level, action = "none", "Monitor"
                elif days <= 30:
                    risk_level, action = "high", "Urgent: review return or discount options"
                elif days <= 90:
                    risk_level = "high" if share >= 0.2 else "medium"
                    action = "Prioritize FEFO; review return or discount"
                else:
                    risk_level = "medium" if share >= 0.5 else "low"
                    action = "Monitor demand and adjust future orders"

            risk_egp = round(unsold * price, 2)
            results.append({
                "batch_id": b.id,
                "medicine_id": m.id,
                "medicine": m.name_en,
                "medicine_ar": m.name_ar,
                "batch_code": b.batch_code,
                "quantity": qty,
                "days_to_expiry": days,
                "predicted_daily_demand": round(daily, 3),
                "forecast_demand_until_expiry": round(forecast, 1),
                "predicted_unsold": unsold,
                "predicted_unsold_pessimistic": unsold,
                "egp_at_risk": risk_egp,
                "egp_at_risk_pessimistic": risk_egp,
                "risk_level": risk_level,
                "suggested_action": action,
                "model_source": self.source,
            })
        return results


predictor = DemandPredictor()
