# ExpiryGuard

Full-stack pharmacy inventory and expiry-risk decision-support application (**FastAPI**, **PostgreSQL**, **LightGBM**, and **HTML/CSS/JS**).

> **Scope:** Application code, Clinical Dashboard UI, PostgreSQL schema/ETL loader, and LightGBM `ExpiryRiskModel` (`v1.1`) serving integration.  
> **Safety Note:** Decision support only — expired stock must never be sold; the API blocks linked sales of expired batches.

---

## Quickstart (Local Python & PostgreSQL)

Requires **Python 3.11+** and **PostgreSQL 15+**.

```powershell
# 1. Create virtual environment and install dependencies
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Configure database and model paths
Copy-Item .env.example .env
# Edit .env with your PostgreSQL credentials (database: expiryguard)

# 3. Validate bundled data/*.csv.gz + LightGBM scoring (optional dry-run)
python scripts/load_data.py --dry-run

# 4. Create schema, bulk-load ~1.4M rows, and precompute predictions
python scripts/load_data.py --truncate

# 5. Start the web server
uvicorn app.main:app --reload
```

Open <http://localhost:8000> (API docs at <http://localhost:8000/docs>, health at <http://localhost:8000/api/health>).

---

## Repository Layout

| Path | Purpose |
| :--- | :--- |
| [app/](app/) | FastAPI routes, SQLAlchemy models, prediction adapter, and Clinical Dashboard UI |
| [ml/](ml/) | `ExpiryRiskModel` serving package (`features.py`, `predict.py`) |
| [models/](models/) | Trained LightGBM model (`expiryguard_model.joblib`) and hold-out metrics (`metrics.json`) |
| [sql/schema.sql](sql/schema.sql) | Authoritative 7-table PostgreSQL DDL |
| [scripts/load_data.py](scripts/load_data.py) | High-speed `psycopg` `COPY` loader with batch reconstruction |
| [data/](data/) | Bundled lossless `.csv.gz` datasets (3 files, ~86.4 MB total) for PostgreSQL seeding |

---

## Full Technical Documentation

For the complete **folder architecture, web & database diagrams, REST API reference, verification results, and important notes for cloud/deployment teammates** (including excluding `data/` from container builds and Linux runtime dependencies), see **[APP_ARCHITECTURE_AND_HANDOFF.md](APP_ARCHITECTURE_AND_HANDOFF.md)**.
