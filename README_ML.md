# ExpiryGuard: ML component

Input: the data team's `mapped_sales.csv`, `mapped_stock.csv`, `drug_mapping.csv` in `data/`
(not committed: the CSV files are larger than GitHub's 100 MB file limit).
Output: `models/expiryguard_model.joblib`, loaded by the FastAPI app.

## Run

    pip install -r requirements-ml.txt
    python -m ml.train     # evaluate on hold-out, then fit final model (~1.5 min)
    python -m ml.demo      # score a demo batch inventory -> outputs/expiry_risk_predictions.csv

## How it works

1. **Demand forecast.** One LightGBM model for all medicines. A training row is
   (medicine, snapshot date, horizon h in 14/30/60/90/180/365 days); the target is units
   sold in the next h days. Features: recent sales rates over 7 to 364 days, how often and
   how recently it sold, same window last year, time of year, price, category, form, unit,
   and how many days the shelf was empty (zero sales on an out-of-stock day is not low demand).
   The model starts from a recent-average baseline and learns how to correct it.
   A second model predicts a pessimistic (20th percentile) demand.
2. **Expiry risk.** For each batch, forecast demand until its expiry date (interpolated
   between horizons). Batches of the same medicine are consumed earliest-expiry-first (FEFO).
   `predicted_unsold = quantity - demand it can get`; `egp_at_risk = predicted_unsold x price`.
3. **Recommendation.** Rules in `ml/predict.py::_decide` (expired / return or discount /
   discount / order less / monitor). Stock decisions only; expired stock is never to be sold.

## Evaluation (time-based: train on labels up to 2024-12-31, test on 2025)

See `outputs/forecast_metrics.csv`, `outputs/risk_metrics.csv`, `models/metrics.json`.
The baselines are "recent average sales x days"; the last-91-day one is the strong one.
`*_v1.csv` are the results of the first model version, kept for comparison.

## Using it in the API

    from ml.predict import ExpiryRiskModel
    model = ExpiryRiskModel.load("models/expiryguard_model.joblib")      # at startup
    table = model.score_batches(batches, sales, products, as_of=date.today(), stock=stock)

| DataFrame | Columns |
|---|---|
| `batches`  | drug_code, batch_number, quantity, expiry_date |
| `sales`    | drug_code, date, quantity (last 730 days; fewer works, 90+ recommended) |
| `products` | drug_code, category, route_group, unit, unit_price_egp, (name_en, name_ar) |
| `stock` (optional) | drug_code, date, on_hand: end-of-day balance on the days it changed |

Pass all the pharmacy's sales, not only those of the scored medicines.

Returns one row per batch, sorted by `egp_at_risk`, with `days_to_expiry`,
`forecast_demand_until_expiry`, `predicted_unsold`, `predicted_unsold_pessimistic`,
`egp_at_risk`, `risk_level` (expired/high/medium/low/none) and `suggested_action`.
The image needs `lightgbm`, `scikit-learn`, `pandas`, `numpy`, `joblib` (same versions as training).
