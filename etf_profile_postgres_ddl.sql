-- PostgreSQL DDL for RAW.ETF_PROFILE sync
-- Auto-generated DDL

CREATE SCHEMA IF NOT EXISTS raw;

DROP TABLE IF EXISTS raw.etf_profile CASCADE;

CREATE TABLE raw.etf_profile (
    symbol_id NUMERIC(38,0) NOT NULL,
    symbol VARCHAR(20) NOT NULL,
    net_assets TEXT NOT NULL,
    net_expense_ratio TEXT NOT NULL,
    portfolio_turnover TEXT NOT NULL,
    dividend_yield TEXT NOT NULL,
    inception_date TEXT NOT NULL,
    leveraged TEXT NOT NULL,
    sectors JSONB NOT NULL,
    holdings JSONB NOT NULL,
    load_date DATE NOT NULL
);

-- Add indexes for performance
CREATE INDEX IF NOT EXISTS idx_etf_profile_symbol ON raw.etf_profile(symbol);
CREATE INDEX IF NOT EXISTS idx_etf_profile_load_date ON raw.etf_profile(load_date);
CREATE INDEX IF NOT EXISTS idx_etf_profile_symbol_id ON raw.etf_profile(symbol_id);