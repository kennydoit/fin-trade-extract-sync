-- PostgreSQL DDL for RAW.ETL_WATERMARKS sync
-- All columns nullable to handle real-world data

CREATE SCHEMA IF NOT EXISTS raw;

DROP TABLE IF EXISTS raw.etl_watermarks CASCADE;

CREATE TABLE raw.etl_watermarks (
    table_name VARCHAR(100) NOT NULL,
    symbol_id NUMERIC(38,0) NOT NULL,
    symbol VARCHAR(20),
    name VARCHAR(255),
    exchange VARCHAR(64),
    asset_type VARCHAR(64),
    status VARCHAR(12),
    api_eligible VARCHAR(3),
    ipo_date DATE,
    delisting_date DATE,
    first_fiscal_date DATE,
    last_fiscal_date DATE,
    last_successful_run TEXT,
    consecutive_failures NUMERIC(5,0),
    created_at TEXT,
    updated_at TEXT
);

-- Add indexes for performance
CREATE INDEX IF NOT EXISTS idx_etl_watermarks_symbol ON raw.etl_watermarks(symbol);
CREATE INDEX IF NOT EXISTS idx_etl_watermarks_symbol_id ON raw.etl_watermarks(symbol_id);
CREATE INDEX IF NOT EXISTS idx_etl_watermarks_table_name ON raw.etl_watermarks(table_name);