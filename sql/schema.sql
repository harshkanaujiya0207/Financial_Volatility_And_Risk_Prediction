-- One row per asset
CREATE TABLE IF NOT EXISTS analytics.dim_asset (
    asset_id    SERIAL PRIMARY KEY,
    asset_name  TEXT NOT NULL UNIQUE,
    ticker      TEXT NOT NULL,
    asset_class TEXT,
    source      TEXT,
    unit        TEXT,
    currency    TEXT,
    price_type  TEXT,
    notes       TEXT
);

-- One row per asset per day (prices)
CREATE TABLE IF NOT EXISTS analytics.fact_price (
    price_date   DATE NOT NULL,
    asset_id     INT  NOT NULL REFERENCES analytics.dim_asset (asset_id),
    open         DOUBLE PRECISION,
    high         DOUBLE PRECISION,
    low          DOUBLE PRECISION,
    close        DOUBLE PRECISION NOT NULL,
    adj_close    DOUBLE PRECISION NOT NULL,
    volume       DOUBLE PRECISION,
    daily_return DOUBLE PRECISION,
    log_return   DOUBLE PRECISION,
    is_outlier   BOOLEAN,
    PRIMARY KEY (price_date, asset_id)
);

-- One row per yield series per day (percent, not price)
CREATE TABLE IF NOT EXISTS analytics.fact_yield (
    yield_date DATE NOT NULL,
    series     TEXT NOT NULL,
    yield_pct  DOUBLE PRECISION NOT NULL,
    PRIMARY KEY (yield_date, series)
);

-- Indexes make date and asset searches fast
CREATE INDEX IF NOT EXISTS idx_fact_price_asset_date
    ON analytics.fact_price (asset_id, price_date);
CREATE INDEX IF NOT EXISTS idx_fact_yield_series_date
    ON analytics.fact_yield (series, yield_date);