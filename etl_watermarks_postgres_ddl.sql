-- PostgreSQL DDL for RAW.ETL_WATERMARKS sync
-- Auto-generated DDL

CREATE SCHEMA IF NOT EXISTS raw;

DROP TABLE IF EXISTS raw.etl_watermarks CASCADE;

CREATE TABLE raw.etl_watermarks (
    table_name VARCHAR(100) NOT NULL,
    symbol_id NUMERIC(38,0) NOT NULL,
    symbol VARCHAR(20) NOT NULL,
    name VARCHAR(255) NOT NULL,
    exchange VARCHAR(64) NOT NULL,
    asset_type VARCHAR(64) NOT NULL,
    status VARCHAR(12) NOT NULL,
    api_eligible VARCHAR(3) NOT NULL,
    ipo_date DATE NOT NULL,
    delisting_date DATE NOT NULL,
    first_fiscal_date DATE NOT NULL,
    last_fiscal_date DATE NOT NULL,
    last_successful_run TEXT NOT NULL,
    consecutive_failures NUMERIC(5,0) NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- Add indexes for performance
CREATE INDEX IF NOT EXISTS idx_etl_watermarks_symbol ON raw.etl_watermarks(symbol);
CREATE INDEX IF NOT EXISTS idx_etl_watermarks_symbol_id ON raw.etl_watermarks(symbol_id);