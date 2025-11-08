-- PostgreSQL DDL for RAW.ECONOMIC_INDICATORS sync
-- All columns nullable to handle real-world data

CREATE SCHEMA IF NOT EXISTS raw;

DROP TABLE IF EXISTS raw.economic_indicators CASCADE;

CREATE TABLE raw.economic_indicators (
    indicator_name TEXT,
    function_name TEXT,
    maturity TEXT,
    date DATE NOT NULL,
    interval TEXT,
    unit TEXT,
    value DOUBLE PRECISION NOT NULL,
    name TEXT,
    run_id TEXT,
    load_date DATE
);

-- Add indexes for performance
CREATE INDEX IF NOT EXISTS idx_economic_indicators_date ON raw.economic_indicators(date);
CREATE INDEX IF NOT EXISTS idx_economic_indicators_load_date ON raw.economic_indicators(load_date);