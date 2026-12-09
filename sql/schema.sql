-- ExpiryGuard PostgreSQL Schema
-- Normalized relational model for:
--   1. drug_mapping.csv   -> medicines
--   2. mapped_sales.csv   -> batches + sales
--   3. mapped_stock.csv   -> warehouses + suppliers + stock_movements + active batch quantities
--   4. ML inference       -> predictions

CREATE TABLE IF NOT EXISTS medicines (
    id SERIAL PRIMARY KEY,
    drug_code VARCHAR(32) UNIQUE,
    name_en VARCHAR(255) NOT NULL,
    name_ar VARCHAR(255),
    name_source_id VARCHAR(255),
    active_ingredient TEXT,
    ingredient_found VARCHAR(100),
    manufacturer VARCHAR(255),
    category VARCHAR(32),
    unit VARCHAR(32),
    route_group VARCHAR(32),
    route_eg VARCHAR(32),
    strength_mg NUMERIC(14, 4),
    unit_price NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (unit_price >= 0),
    unit_price_idr NUMERIC(14, 2) CHECK (unit_price_idr IS NULL OR unit_price_idr >= 0),
    mapping_status VARCHAR(20) CHECK (mapping_status IS NULL OR mapping_status IN ('confirmed', 'approximate', 'unmapped')),
    status_reason TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_medicines_name_en ON medicines (name_en);
CREATE INDEX IF NOT EXISTS ix_medicines_category ON medicines (category);
CREATE INDEX IF NOT EXISTS ix_medicines_route_group ON medicines (route_group);


CREATE TABLE IF NOT EXISTS warehouses (
    id SERIAL PRIMARY KEY,
    name VARCHAR(64) NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


CREATE TABLE IF NOT EXISTS suppliers (
    id SERIAL PRIMARY KEY,
    code VARCHAR(64) NOT NULL UNIQUE,
    name VARCHAR(128) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


CREATE TABLE IF NOT EXISTS batches (
    id SERIAL PRIMARY KEY,
    medicine_id INTEGER NOT NULL REFERENCES medicines(id) ON DELETE CASCADE,
    batch_code VARCHAR(80) NOT NULL,
    expiry_date DATE NOT NULL,
    quantity INTEGER NOT NULL DEFAULT 0 CHECK (quantity >= 0),
    purchase_price NUMERIC(12, 2) NOT NULL DEFAULT 0 CHECK (purchase_price >= 0),
    expiry_source VARCHAR(24) NOT NULL DEFAULT 'manual' CHECK (expiry_source IN ('manual', 'sales_file', 'synthetic')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_batches_med_code_expiry UNIQUE (medicine_id, batch_code, expiry_date)
);

CREATE INDEX IF NOT EXISTS ix_batches_medicine_id ON batches (medicine_id);
CREATE INDEX IF NOT EXISTS ix_batches_expiry_date ON batches (expiry_date);
CREATE INDEX IF NOT EXISTS ix_batches_active_expiry ON batches (expiry_date) WHERE quantity > 0;


CREATE TABLE IF NOT EXISTS sales (
    id BIGSERIAL PRIMARY KEY,
    source_row_number INTEGER UNIQUE,
    invoice_number VARCHAR(32),
    medicine_id INTEGER NOT NULL REFERENCES medicines(id) ON DELETE CASCADE,
    batch_id INTEGER REFERENCES batches(id) ON DELETE SET NULL,
    sale_date DATE NOT NULL DEFAULT CURRENT_DATE,
    sale_time TIME,
    quantity NUMERIC(12, 2) NOT NULL CHECK (quantity > 0),
    unit VARCHAR(32),
    unit_price_egp NUMERIC(12, 2),
    total_price_egp NUMERIC(14, 2),
    unit_price_idr NUMERIC(14, 2),
    total_price_idr NUMERIC(16, 2),
    days_to_expiry_at_sale INTEGER,
    expiry_status VARCHAR(24) CHECK (expiry_status IS NULL OR expiry_status IN ('on_or_after_sale', 'before_sale', 'missing')),
    category_review BOOLEAN NOT NULL DEFAULT FALSE,
    batch_review BOOLEAN NOT NULL DEFAULT FALSE,
    price_review BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS ix_sales_date_id ON sales (sale_date DESC, id DESC);
CREATE INDEX IF NOT EXISTS ix_sales_med_date ON sales (medicine_id, sale_date);
CREATE INDEX IF NOT EXISTS ix_sales_invoice ON sales (invoice_number);
CREATE INDEX IF NOT EXISTS ix_sales_batch_id ON sales (batch_id);


CREATE TABLE IF NOT EXISTS stock_movements (
    id BIGSERIAL PRIMARY KEY,
    source_row_number INTEGER UNIQUE,
    movement_date DATE NOT NULL,
    movement_time TIME,
    warehouse_id INTEGER NOT NULL REFERENCES warehouses(id) ON DELETE RESTRICT,
    supplier_id INTEGER REFERENCES suppliers(id) ON DELETE SET NULL,
    medicine_id INTEGER NOT NULL REFERENCES medicines(id) ON DELETE CASCADE,
    document_number VARCHAR(64),
    transaction_type VARCHAR(64) NOT NULL,
    transaction_group VARCHAR(32) NOT NULL CHECK (
        transaction_group IN (
            'Sale',
            'Transfer',
            'Purchase',
            'Stock count',
            'Stock count import',
            'Product data import',
            'Product master entry',
            'Return'
        )
    ),
    drug_type VARCHAR(24),
    stock_status VARCHAR(16),
    unit VARCHAR(32),
    initial_stock INTEGER NOT NULL,
    stock_in INTEGER NOT NULL DEFAULT 0 CHECK (stock_in >= 0),
    stock_out INTEGER NOT NULL DEFAULT 0 CHECK (stock_out >= 0),
    remaining_stock INTEGER NOT NULL,
    category_review BOOLEAN NOT NULL DEFAULT FALSE,
    negative_stock BOOLEAN NOT NULL DEFAULT FALSE,
    balance_valid BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE INDEX IF NOT EXISTS ix_stock_med_wh_dt
    ON stock_movements (medicine_id, warehouse_id, movement_date, movement_time, id);
CREATE INDEX IF NOT EXISTS ix_stock_date_group ON stock_movements (movement_date, transaction_group);
CREATE INDEX IF NOT EXISTS ix_stock_doc ON stock_movements (document_number);
CREATE INDEX IF NOT EXISTS ix_stock_supplier ON stock_movements (supplier_id);


CREATE TABLE IF NOT EXISTS predictions (
    id SERIAL PRIMARY KEY,
    batch_id INTEGER NOT NULL UNIQUE REFERENCES batches(id) ON DELETE CASCADE,
    as_of_date DATE NOT NULL,
    days_to_expiry INTEGER NOT NULL,
    predicted_daily_demand NUMERIC(12, 4) NOT NULL,
    forecast_demand_until_expiry NUMERIC(12, 2) NOT NULL DEFAULT 0,
    predicted_unsold INTEGER NOT NULL,
    predicted_unsold_pessimistic INTEGER NOT NULL DEFAULT 0,
    egp_at_risk NUMERIC(12, 2) NOT NULL,
    egp_at_risk_pessimistic NUMERIC(12, 2) NOT NULL DEFAULT 0,
    risk_level VARCHAR(16) NOT NULL CHECK (risk_level IN ('expired', 'high', 'medium', 'low', 'none')),
    suggested_action VARCHAR(200) NOT NULL,
    model_source VARCHAR(80) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_predictions_risk_egp ON predictions (risk_level, egp_at_risk DESC);
CREATE INDEX IF NOT EXISTS ix_predictions_as_of ON predictions (as_of_date);
