-- PostgreSQL DDL for RAW.COMPANY_OVERVIEW sync
-- All columns nullable to handle real-world data

CREATE SCHEMA IF NOT EXISTS raw;

DROP TABLE IF EXISTS raw.company_overview CASCADE;

CREATE TABLE raw.company_overview (
    symbol_id NUMERIC(38,0) NOT NULL,
    symbol VARCHAR(20) NOT NULL,
    asset_type VARCHAR(50),
    name VARCHAR(500),
    description TEXT,
    cik VARCHAR(20),
    exchange VARCHAR(50),
    currency VARCHAR(10),
    country VARCHAR(100),
    sector VARCHAR(100),
    industry VARCHAR(200),
    address TEXT,
    official_site VARCHAR(500),
    fiscal_year_end VARCHAR(50),
    latest_quarter DATE,
    processed_date DATE,
    load_date VARCHAR(50),
    updated_at TEXT
);

-- Add indexes for performance
CREATE INDEX IF NOT EXISTS idx_company_overview_symbol ON raw.company_overview(symbol);
CREATE INDEX IF NOT EXISTS idx_company_overview_load_date ON raw.company_overview(load_date);
CREATE INDEX IF NOT EXISTS idx_company_overview_symbol_id ON raw.company_overview(symbol_id);