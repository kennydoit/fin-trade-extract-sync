-- PostgreSQL DDL for RAW.INSIDER_TRANSACTIONS sync
-- Auto-generated DDL

CREATE SCHEMA IF NOT EXISTS raw;

DROP TABLE IF EXISTS raw.insider_transactions CASCADE;

CREATE TABLE raw.insider_transactions (
    symbol VARCHAR(20) NOT NULL,
    transaction_date DATE NOT NULL,
    transaction_type VARCHAR(50) NOT NULL,
    shares NUMERIC(38,2) NOT NULL,
    price_per_share NUMERIC(38,4) NOT NULL,
    insider_name VARCHAR(255) NOT NULL,
    insider_title VARCHAR(255) NOT NULL,
    symbol_id NUMERIC(38,0) NOT NULL,
    load_date DATE NOT NULL
);

-- Add indexes for performance
CREATE INDEX IF NOT EXISTS idx_insider_transactions_symbol ON raw.insider_transactions(symbol);
CREATE INDEX IF NOT EXISTS idx_insider_transactions_load_date ON raw.insider_transactions(load_date);
CREATE INDEX IF NOT EXISTS idx_insider_transactions_symbol_id ON raw.insider_transactions(symbol_id);