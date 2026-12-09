import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker


def normalize_sqlalchemy_url(url: str) -> str:
    """Ensure SQLAlchemy uses psycopg v3 even when DATABASE_URL omits +psycopg."""
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


def raw_psycopg_url(url: str | None = None) -> str:
    """Return a plain postgresql:// DSN suitable for psycopg.connect()."""
    dsn = url or DATABASE_URL
    if dsn.startswith("postgresql+psycopg://"):
        return "postgresql://" + dsn[len("postgresql+psycopg://"):]
    if dsn.startswith("postgres://"):
        return "postgresql://" + dsn[len("postgres://"):]
    return dsn


DATABASE_URL = normalize_sqlalchemy_url(
    os.getenv("DATABASE_URL", "postgresql+psycopg://expiryguard:expiryguard@localhost:5432/expiryguard")
)
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


_PG_MIGRATION_STATEMENTS = (
    # medicines
    "ALTER TABLE medicines ADD COLUMN IF NOT EXISTS drug_code VARCHAR(32);",
    "ALTER TABLE medicines ADD COLUMN IF NOT EXISTS name_source_id VARCHAR(255);",
    "ALTER TABLE medicines ADD COLUMN IF NOT EXISTS ingredient_found VARCHAR(100);",
    "ALTER TABLE medicines ADD COLUMN IF NOT EXISTS category VARCHAR(32);",
    "ALTER TABLE medicines ADD COLUMN IF NOT EXISTS unit VARCHAR(32);",
    "ALTER TABLE medicines ADD COLUMN IF NOT EXISTS route_group VARCHAR(32);",
    "ALTER TABLE medicines ADD COLUMN IF NOT EXISTS route_eg VARCHAR(32);",
    "ALTER TABLE medicines ADD COLUMN IF NOT EXISTS strength_mg NUMERIC(14, 4);",
    "ALTER TABLE medicines ADD COLUMN IF NOT EXISTS unit_price_idr NUMERIC(14, 2);",
    "ALTER TABLE medicines ADD COLUMN IF NOT EXISTS mapping_status VARCHAR(20);",
    "ALTER TABLE medicines ADD COLUMN IF NOT EXISTS status_reason TEXT;",
    "ALTER TABLE medicines ALTER COLUMN name_en TYPE VARCHAR(255);",
    "ALTER TABLE medicines ALTER COLUMN name_ar TYPE VARCHAR(255);",
    "ALTER TABLE medicines ALTER COLUMN manufacturer TYPE VARCHAR(255);",
    "ALTER TABLE medicines ALTER COLUMN active_ingredient TYPE TEXT;",
    "CREATE INDEX IF NOT EXISTS ix_medicines_category ON medicines (category);",
    "CREATE INDEX IF NOT EXISTS ix_medicines_route_group ON medicines (route_group);",
    "CREATE UNIQUE INDEX IF NOT EXISTS uq_medicines_drug_code ON medicines (drug_code);",
    # batches
    "ALTER TABLE batches ADD COLUMN IF NOT EXISTS expiry_source VARCHAR(24) NOT NULL DEFAULT 'manual';",
    "CREATE INDEX IF NOT EXISTS ix_batches_active_expiry ON batches (expiry_date) WHERE quantity > 0;",
    # sales
    "ALTER TABLE sales ADD COLUMN IF NOT EXISTS source_row_number INTEGER;",
    "ALTER TABLE sales ADD COLUMN IF NOT EXISTS invoice_number VARCHAR(32);",
    "ALTER TABLE sales ADD COLUMN IF NOT EXISTS sale_time TIME;",
    "ALTER TABLE sales ADD COLUMN IF NOT EXISTS unit VARCHAR(32);",
    "ALTER TABLE sales ADD COLUMN IF NOT EXISTS unit_price_egp NUMERIC(12, 2);",
    "ALTER TABLE sales ADD COLUMN IF NOT EXISTS total_price_egp NUMERIC(14, 2);",
    "ALTER TABLE sales ADD COLUMN IF NOT EXISTS unit_price_idr NUMERIC(14, 2);",
    "ALTER TABLE sales ADD COLUMN IF NOT EXISTS total_price_idr NUMERIC(16, 2);",
    "ALTER TABLE sales ADD COLUMN IF NOT EXISTS days_to_expiry_at_sale INTEGER;",
    "ALTER TABLE sales ADD COLUMN IF NOT EXISTS expiry_status VARCHAR(24);",
    "ALTER TABLE sales ADD COLUMN IF NOT EXISTS category_review BOOLEAN NOT NULL DEFAULT FALSE;",
    "ALTER TABLE sales ADD COLUMN IF NOT EXISTS batch_review BOOLEAN NOT NULL DEFAULT FALSE;",
    "ALTER TABLE sales ADD COLUMN IF NOT EXISTS price_review BOOLEAN NOT NULL DEFAULT FALSE;",
    "ALTER TABLE sales ALTER COLUMN quantity TYPE NUMERIC(12, 2);",
    "CREATE INDEX IF NOT EXISTS ix_sales_date_id ON sales (sale_date DESC, id DESC);",
    "CREATE INDEX IF NOT EXISTS ix_sales_med_date ON sales (medicine_id, sale_date);",
    "CREATE INDEX IF NOT EXISTS ix_sales_invoice ON sales (invoice_number);",
    "CREATE INDEX IF NOT EXISTS ix_sales_batch_id ON sales (batch_id);",
    # predictions
    "ALTER TABLE predictions ADD COLUMN IF NOT EXISTS as_of_date DATE NOT NULL DEFAULT CURRENT_DATE;",
    "ALTER TABLE predictions ADD COLUMN IF NOT EXISTS forecast_demand_until_expiry NUMERIC(12, 2) NOT NULL DEFAULT 0;",
    "ALTER TABLE predictions ADD COLUMN IF NOT EXISTS predicted_unsold_pessimistic INTEGER NOT NULL DEFAULT 0;",
    "ALTER TABLE predictions ADD COLUMN IF NOT EXISTS egp_at_risk_pessimistic NUMERIC(12, 2) NOT NULL DEFAULT 0;",
    "ALTER TABLE predictions ADD COLUMN IF NOT EXISTS risk_level VARCHAR(16) NOT NULL DEFAULT 'none';",
    "ALTER TABLE predictions ALTER COLUMN suggested_action TYPE VARCHAR(200);",
    "CREATE INDEX IF NOT EXISTS ix_predictions_risk_egp ON predictions (risk_level, egp_at_risk DESC);",
    "CREATE INDEX IF NOT EXISTS ix_predictions_as_of ON predictions (as_of_date);",
)


def ensure_schema_migrations(target_engine=None) -> None:
    """Idempotently upgrade legacy PostgreSQL tables to match the current schema."""
    target = target_engine or engine
    if target.dialect.name != "postgresql":
        return
    with target.begin() as conn:
        for stmt in _PG_MIGRATION_STATEMENTS:
            conn.execute(text(stmt))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
