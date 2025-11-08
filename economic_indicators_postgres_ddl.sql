-- PostgreSQL DDL for RAW.ECONOMIC_INDICATORS sync
-- Auto-generated DDL

CREATE SCHEMA IF NOT EXISTS raw;

DROP TABLE IF EXISTS raw.economic_indicators CASCADE;

CREATE TABLE raw.economic_indicators (
    indicator_name TEXT NOT NULL,
    function_name TEXT NOT NULL,
    maturity TEXT NOT NULL,
    date DATE NOT NULL,
    interval TEXT NOT NULL,
    unit TEXT NOT NULL,
    value DOUBLE PRECISION NOT NULL,
    name TEXT NOT NULL,
    run_id TEXT NOT NULL,
    load_date DATE NOT NULL
);

-- Add indexes for performance
CREATE INDEX IF NOT EXISTS idx_economic_indicators_date ON raw.economic_indicators(date);
CREATE INDEX IF NOT EXISTS idx_economic_indicators_load_date ON raw.economic_indicators(load_date);