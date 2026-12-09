# ExpiryGuard — Application, Database & ML Architecture Guide

**Course:** CET 322 — Introduction to Cloud Computing (*One Service, Four Ways*)  
**Scope Documented Here:** Application Development (FastAPI + Clinical Dashboard), PostgreSQL Relational Database & Bulk ETL, and LightGBM ML Model Integration.  
*(Project motivation, background research, and dataset provenance are documented separately in the project overview.)*

---

## 1. Summary of Completed Engineering Work

| Component | Key Deliverables | Highlights |
| :--- | :--- | :--- |
| **Clinical Frontend** | `app/templates/index.html`, `app/static/css/style.css`, `app/static/js/app.js` | Redesigned into a Modern Clinical Dashboard (`#0F2433` sidebar, `Inter` + `tabular-nums`, bar & donut charts, FEFO sale selector, expired-batch guard, search/status/severity filters, 100-row table paging, responsive mobile card tables, WCAG 2.1 AA contrast `16/16` pass, Nielsen heuristics `2.4 -> 4.7/5.0`) |
| **FastAPI Backend** | `app/__init__.py`, `app/main.py`, `app/schemas.py`, `app/database.py` | Stateless REST API with `effective_as_of()` date anchoring, PostgreSQL `predictions` cache with automatic write invalidation, and `ensure_schema_migrations()` idempotent startup upgrades |
| **ML Serving Layer** | `ml/`, `models/expiryguard_model.joblib`, `models/metrics.json`, `app/predictor.py` | Integrated LightGBM `ExpiryRiskModel` (`v1.1`, Tweedie mean + `p20` quantile), 32-feature matrix with real `category`/`route_group`/`unit`, 730-day sales, multi-warehouse carried-forward stock history (`_build_stock_df()`), FEFO batch allocation, and historical-average fallback |
| **Database & Bulk ETL** | `sql/schema.sql`, `app/models.py`, `scripts/load_data.py`, `data/*.csv.gz` | 7-table normalized PostgreSQL schema, 3 lossless `.csv.gz` seed datasets (~86.4 MB total, all `< 50 MB`/file), streaming `psycopg` `COPY` loader, batch reconstruction at `2025-12-31`, and `--dry-run` validation |

---

## 2. Folder Architecture

```text
expiryguard/
├── app/
│   ├── __init__.py              # Loads .env safely without overriding host/container env vars
│   ├── database.py              # SQLAlchemy engine, psycopg v3 URL normalization & startup migrations
│   ├── main.py                  # FastAPI lifespan, REST routes, prediction cache & FEFO/expiry validation
│   ├── models.py                # 7 SQLAlchemy 2.0 ORM models matching sql/schema.sql
│   ├── predictor.py             # Serving adapter for ExpiryRiskModel + stock matrix builder + fallback
│   ├── schemas.py               # Pydantic v2 input/output schemas
│   ├── templates/
│   │   └── index.html           # Single-page Clinical Dashboard 
│   └── static/
│       ├── css/style.css        # Clinical theme, WCAG AA palette 
│       ├── js/app.js            # Hash routing, KPI/charts, FEFO 
│       └── images/
│           └── expiryguard-mark.png
├── data/                        # Lossless gzip-compressed datasets for PostgreSQL initialization (~86.4 MB)
│   ├── drug_mapping.csv.gz      # 0.25 MB  -> 3,935 mapped medicines (includes route_group for LightGBM)
│   ├── mapped_sales.csv.gz      # 41.25 MB -> 618,201 sales transactions
│   └── mapped_stock.csv.gz      # 44.90 MB -> 766,108 stock ledger movements
├── ml/                          # Serving package integrated from ExpiryGuard-ML
│   ├── __init__.py
│   ├── features.py              # 32-feature engineering shared with offline training
│   └── predict.py               # ExpiryRiskModel (mean Tweedie + p20 quantile + FEFO allocation)
├── models/
│   ├── expiryguard_model.joblib # Pre-trained LightGBM artifact (v1.1, 2.84 MB)
│   └── metrics.json             # Hold-out evaluation metrics (14d–365d horizons vs baselines)
├── scripts/
│   └── load_data.py             # Streaming psycopg COPY loader + batch reconstruction + --dry-run
├── sql/
│   └── schema.sql               # Authoritative PostgreSQL DDL (tables, constraints, indexes)
├── .env.example                 # Environment variable template (DATABASE_URL, MODEL_PATH, etc.)
├── .gitignore                   # Ignores .venv/, __pycache__/, .env, models/*.joblib
├── requirements.txt             # Python dependencies (FastAPI, SQLAlchemy, psycopg, LightGBM, pandas)
├── README.md                    # Concise repo landing page & quickstart
└── APP_ARCHITECTURE_AND_HANDOFF.md
```

---

## 3. Web & System Architecture

The application is structured as a **stateless Python/FastAPI tier** paired with a **PostgreSQL database tier**, plus a one-time CLI loader (`scripts/load_data.py`) that populates PostgreSQL from `data/*.csv.gz`.

```mermaid
flowchart LR
    U["Pharmacist Browser - Clinical Dashboard"] -->|HTTP / JSON| API["FastAPI App - app/main.py"]
    API -->|SQLAlchemy 2.0 + psycopg v3| DB["PostgreSQL - 7 Normalized Tables"]
    API -->|Startup cache miss or recalculate| ML["In-Process LightGBM - ExpiryRiskModel v1.1"]
    ML -->|Returns batch risk & actions| API
    CSV["Bundled Seeds - data/*.csv.gz"] -->|One-time COPY ETL| ETL["scripts/load_data.py"]
    ETL -->|Loads rows + precomputes predictions| DB
```

### Runtime Request & Caching Flow
1. **Static & SPA Shell (`GET /`):** FastAPI serves [app/templates/index.html](app/templates/index.html) and static assets under `/static`. Navigation switches hash views (`#overview`, `#inventory`, `#sales`, `#predictions`) without page reloads.
2. **Prediction Caching (`predictions` table):**
   - Computing LightGBM predictions across 3,254 active batches and 766k stock movements takes ~6s in memory, so results are persisted in PostgreSQL's `predictions` table keyed by `batch_id`, `as_of_date`, and `model_source`.
   - `GET /api/predictions` and `GET /api/dashboard` read directly from the cached table in milliseconds whenever all active batches match the current `as_of_date` and `predictor.source`.
   - Any write (`POST/PUT/DELETE` on `/api/medicines`, `/api/batches`, `/api/sales`) deletes stale rows in `predictions`; the next read (or clicking **Recalculate** via `?recalculate=true`) recomputes and stores fresh scores.
3. **Historical `effective_as_of()`:** Because the bundled CSV history covers `2023-01-02` to `2025-12-31`, `effective_as_of()` in [app/main.py](app/main.py) anchors `days_to_expiry`, expiry checks, and predictions to `2025-12-31` whenever the latest DB transaction is >30 days in the past (and automatically uses `date.today()` once newer records exist).
4. **Auto-Migration on Startup:** [app/database.py](app/database.py) rewrites `postgresql://` or `postgres://` URLs to `postgresql+psycopg://` (psycopg v3) and runs `ensure_schema_migrations()` (46 idempotent `ALTER TABLE` / `CREATE INDEX` statements) inside FastAPI's `lifespan` so legacy demo tables upgrade cleanly without `UndefinedColumn` errors.

---

## 4. Database Architecture & Schema

All DDL constraints and indexes live in [sql/schema.sql](sql/schema.sql) and match [app/models.py](app/models.py) 1-to-1.

```mermaid
erDiagram
    medicines ||--o{ batches : "has stock lots"
    medicines ||--o{ sales : "sold in"
    medicines ||--o{ stock_movements : "tracked in"
    batches ||--o{ sales : "linked optionally"
    batches ||--o| predictions : "latest risk score"
    warehouses ||--o{ stock_movements : "holds inventory"
    suppliers ||--o{ stock_movements : "supplies purchases"

    medicines {
        serial id PK
        varchar drug_code UK
        varchar name_en
        varchar name_ar
        varchar name_source_id
        text active_ingredient
        varchar ingredient_found
        varchar manufacturer
        varchar category
        varchar unit
        varchar route_group
        varchar route_eg
        numeric strength_mg
        numeric unit_price
        numeric unit_price_idr
        varchar mapping_status
        text status_reason
        timestamptz created_at
    }
    warehouses {
        serial id PK
        varchar name UK
        timestamptz created_at
    }
    suppliers {
        serial id PK
        varchar code UK
        varchar name
        timestamptz created_at
    }
    batches {
        serial id PK
        integer medicine_id FK
        varchar batch_code
        date expiry_date
        integer quantity
        numeric purchase_price
        varchar expiry_source
        timestamptz created_at
    }
    sales {
        bigserial id PK
        integer source_row_number UK
        varchar invoice_number
        integer medicine_id FK
        integer batch_id FK
        date sale_date
        time sale_time
        numeric quantity
        varchar unit
        numeric unit_price_egp
        numeric total_price_egp
        numeric unit_price_idr
        numeric total_price_idr
        integer days_to_expiry_at_sale
        varchar expiry_status
        boolean category_review
        boolean batch_review
        boolean price_review
    }
    stock_movements {
        bigserial id PK
        integer source_row_number UK
        date movement_date
        time movement_time
        integer warehouse_id FK
        integer supplier_id FK
        integer medicine_id FK
        varchar document_number
        varchar transaction_type
        varchar transaction_group
        varchar drug_type
        varchar stock_status
        varchar unit
        integer initial_stock
        integer stock_in
        integer stock_out
        integer remaining_stock
        boolean category_review
        boolean negative_stock
        boolean balance_valid
    }
    predictions {
        serial id PK
        integer batch_id FK "unique"
        date as_of_date
        integer days_to_expiry
        numeric predicted_daily_demand
        numeric forecast_demand_until_expiry
        integer predicted_unsold
        integer predicted_unsold_pessimistic
        numeric egp_at_risk
        numeric egp_at_risk_pessimistic
        varchar risk_level
        varchar suggested_action
        varchar model_source
        timestamptz created_at
    }
```

### Normalized Tables & Dataset Edge Cases Handled

| Table | Verified Rows | Key Constraints & Design Notes |
| :--- | :---: | :--- |
| **`medicines`** | **3,935** | `drug_code` is `UNIQUE` (nullable for manual UI entries); `active_ingredient` & `status_reason` use `TEXT` for formulas up to 391 chars; `CHECK` enforces non-negative prices and valid `mapping_status` |
| **`warehouses`** | **2** | Extracted from stock ledger (`Apotek`, `Gudang Obat 1`) |
| **`suppliers`** | **133** | Extracted from `Pembelian (<name>)` purchase strings in `mapped_stock.csv` |
| **`batches`** | **37,759** *(3,254 active)* | `UNIQUE (medicine_id, batch_code, expiry_date)` handles same batch code across multiple expiry dates; active quantities at `2025-12-31` (`113,315` units) are reconstructed across up to 2 recently sold batches per stocked medicine (`254` `SYN-*` synthetic batches where no valid sales batch exists) |
| **`sales`** | **618,201** | `quantity` uses `NUMERIC(12,2)` (supports fractional row `10.3`); `batch_id` is nullable (`ON DELETE SET NULL`, handles 3 missing-batch rows); indexed on `(sale_date DESC, id DESC)` and `(medicine_id, sale_date)` |
| **`stock_movements`** | **766,108** | Signed `initial_stock` & `remaining_stock` preserve ledger negative balances (`-525` to `200,211`); composite index `(medicine_id, warehouse_id, movement_date, movement_time, id)` speeds `DISTINCT ON` end-of-day stock queries |
| **`predictions`** | **3,254** | 1-to-1 `UNIQUE batch_id` (`ON DELETE CASCADE`); stores mean + `p20` pessimistic unsold forecasts, EGP exposure, and `risk_level IN ('expired','high','medium','low','none')` |

---

## 5. Backend REST API & ML Integration

### REST Endpoints (`app/main.py`)

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/` | Serves the Clinical Dashboard SPA (`index.html`) |
| `GET` | `/api/health` | DB connectivity, `model` (`trained_model` vs fallback), `model_version`, `model_path`, `model_error`, `as_of_date` |
| `GET / POST` | `/api/medicines` | Lists all medicines or creates a medicine (`409` on duplicate `drug_code`) |
| `PUT / DELETE` | `/api/medicines/{id}` | Updates or deletes a medicine and invalidates cached `predictions` |
| `GET / POST` | `/api/batches` | Lists batches (`active_only=true`, `limit`, `medicine_id`) with `days_to_expiry`, or adds a batch |
| `PUT / DELETE` | `/api/batches/{id}` | Updates or deletes a batch and invalidates cached `predictions` |
| `GET / POST` | `/api/sales` | Lists latest 100 sales (with resolved `batch_code`); records a sale (blocks expired, fractional-linked, or over-stock batch sales) |
| `GET` | `/api/predictions` | Reads cached predictions or triggers LightGBM recomputation (`?recalculate=true&as_of=YYYY-MM-DD`) |
| `GET` | `/api/dashboard` | KPI counts, 90-day expiry count, total `egp_at_risk`, `as_of_date` |
| `GET` | `/api/analytics` | Summary counts and top 8 risk items |

### ML Serving Pipeline (`app/predictor.py` + `ml/`)
- **Artifact Loading:** `DemandPredictor` resolves `MODEL_PATH` (default `<repo_root>/models/expiryguard_model.joblib`) and calls `ExpiryRiskModel.load()`. If missing or incompatible, it stays healthy on the 30-day FEFO fallback and exposes `load_error` in `/api/health`.
- **Feature Construction:** `recompute_and_save_predictions()` queries SQL-aggregated daily sales over 730 days and SQL `DISTINCT ON` end-of-day balances from `stock_movements`. `_build_stock_df()` pivots per warehouse, forward-fills across the 730-day window, clips negatives at `0`, sums across warehouses, and passes changed days into `ExpiryRiskModel.score_batches()` alongside `category`, `route_group`, `unit`, and `unit_price`.
- **Unambiguous Batch Mapping:** `batch_number` passed to LightGBM uses `str(batch.id)` so rows with identical `batch_code` values never collide when mapping scores back.
- **Hold-Out Benchmarks (`models/metrics.json`):** Trained on `681,317` rows up to `2024-12-31`, evaluated on `396,727` rows in 2025 (`p20_coverage = 0.8794`):
  - **14d WAPE:** `0.3880` vs `0.4003` (`last-91-day` baseline)
  - **30d WAPE:** `0.3137` vs `0.3248`
  - **60d WAPE / Risk F1:** `0.2778` vs `0.2874` / **F1 `0.7900`** (Precision `0.8260`)
  - **90d WAPE / Risk F1:** `0.2729` vs `0.2804` / **F1 `0.7333`** (Precision `0.7987`)
  - **180d WAPE:** `0.2753` vs `0.2951`
  - **365d WAPE:** `0.2640` vs `0.2800`

---

## 6. Frontend Clinical Dashboard (`app/templates/` & `app/static/`)

- **Views (`app.js`):** `#overview` (expired alert banner, 4 KPI cards, expiry-window bar chart, batch-health donut chart, priority table), `#inventory` (FEFO batches + live search/status filter + Medicine catalogue with RTL Arabic names + `<dialog>` modals), `#sales` (FEFO batch auto-selection, expired-batch filter & hint, `max` stock validation), `#predictions` (severity filter chips + Recalculate).
- **Scale & Accessibility:** `pagedTable()` renders 100 rows per step with `Show 100 more`; tables collapse into key-value cards at `<= 640px`; `16/16` audited UI color pairs meet WCAG 2.1 AA (`>= 4.5:1`), with skip navigation, `aria-current`, `aria-invalid`, and keyboard drawer/modal support.

---

## 7. Local Setup & Verification

### Local Commands (Python 3.11+ & PostgreSQL 15+)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

Copy-Item .env.example .env
# Edit .env and set DATABASE_URL to your PostgreSQL credentials (database: expiryguard)

# Create schema, load all 3 bundled data/*.csv.gz files, and precompute predictions:
python scripts/load_data.py --truncate

# Start API & dashboard:
uvicorn app.main:app --reload
```

### Observed Verification Status

| Check | Status | Observed Result |
| :--- | :---: | :--- |
| **PostgreSQL DDL & Startup Migrations** | **Passed** | All 7 ORM tables compiled with PostgreSQL dialect; 46 migration statements verified |
| **LightGBM Model Unit Check** | **Passed** | `source=trained_model`, `version=1.1`, `error=None` across multi-batch FEFO, expired batch, duplicate code, and empty inputs |
| **Full `data/*.csv.gz` `--dry-run`** | **Passed** | Read `data/*.csv.gz` in `13.2s` (`3,935` medicines, `618,201` sales, `766,108` stock rows, `37,759` batches / `3,254` active); LightGBM scored `3,254` batches in `5.97s` (`199` at risk, `227,477.10 EGP`) |
| **Frontend UX & WCAG Audit** | **Passed** | Inspected `1440px` & `390px` renders across all 4 views (mock harness); `16/16` contrast pairs pass AA |
| **Live PostgreSQL Load (`--truncate`)** | **Host Step** | Run locally once `.env` `DATABASE_URL` points to your PostgreSQL password |

---

## 8. Important Notes for Cloud & Deployment Teammates

1. **Exclude `data/` from Container Builds (`.dockerignore`):**  
   When building Docker images for the app, add `data/` to your `.dockerignore` so the **~86.4 MB** seed `.csv.gz` files are **not** baked into every app replica container. The app reads exclusively from PostgreSQL at runtime; `data/*.csv.gz` is only needed once by `scripts/load_data.py` (or a one-off init job) to populate the database.
2. **Install `libgomp1` on Linux VMs & Containers:**  
   LightGBM requires OpenMP (`libgomp.so.1`). On Debian/Ubuntu VMs or `python:3.11-slim` / `3.12-slim` containers, run `apt-get update && apt-get install -y --no-install-recommends libgomp1` before starting Uvicorn.
3. **Always Include `ml/` Alongside `app/` and `models/`:**  
   `models/expiryguard_model.joblib` unpickles `ml.predict.ExpiryRiskModel`. Omitting `ml/` causes `ModuleNotFoundError: No module named 'ml'` (the app will silently degrade to `historical_average_fallback`).
4. **Pre-Seed Before Scaling Replicas (Kubernetes / Hybrid):**  
   Because the FastAPI tier is stateless and `predictions` lives in PostgreSQL, run `scripts/load_data.py --truncate` once against the shared PostgreSQL instance *before* scaling to 2–4 Pods so every replica immediately serves real data without racing on startup seeding.
