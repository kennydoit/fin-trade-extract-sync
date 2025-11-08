-- PostgreSQL DDL for RAW.COMPANY_OVERVIEW sync
-- Auto-generated DDL

CREATE SCHEMA IF NOT EXISTS raw;

DROP TABLE IF EXISTS raw.company_overview CASCADE;

CREATE TABLE raw.company_overview (
    symbol_id NUMERIC(38,0) NOT NULL,
    symbol VARCHAR(20) NOT NULL,
    asset_type VARCHAR(50) NOT NULL,
    name VARCHAR(500) NOT NULL,
    description TEXT NOT NULL,
    cik VARCHAR(20) NOT NULL,
    exchange VARCHAR(50) NOT NULL,
    currency VARCHAR(10) NOT NULL,
    country VARCHAR(100) NOT NULL,
    sector VARCHAR(100) NOT NULL,
    industry VARCHAR(200) NOT NULL,
    address TEXT NOT NULL,
    official_site VARCHAR(500) NOT NULL,
    fiscal_year_end VARCHAR(50) NOT NULL,
    latest_quarter DATE NOT NULL,
    processed_date DATE NOT NULL,
    load_date VARCHAR(50) NOT NULL,
    updated_at TEXT NOT NULL
);

-- Add indexes for performance
CREATE INDEX IF NOT EXISTS idx_company_overview_symbol ON raw.company_overview(symbol);
CREATE INDEX IF NOT EXISTS idx_company_overview_load_date ON raw.company_overview(load_date);
CREATE INDEX IF NOT EXISTS idx_company_overview_symbol_id ON raw.company_overview(symbol_id);