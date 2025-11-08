-- PostgreSQL DDL for RAW.FRED_COMMODITIES sync
-- Auto-generated DDL

CREATE SCHEMA IF NOT EXISTS raw;

DROP TABLE IF EXISTS raw.fred_commodities CASCADE;

CREATE TABLE raw.fred_commodities (
    commodity TEXT NOT NULL,
    date DATE NOT NULL,
    value DOUBLE PRECISION NOT NULL,
    update_frequency TEXT NOT NULL,
    load_date DATE NOT NULL
);

-- Add indexes for performance
CREATE INDEX IF NOT EXISTS idx_fred_commodities_date ON raw.fred_commodities(date);
CREATE INDEX IF NOT EXISTS idx_fred_commodities_load_date ON raw.fred_commodities(load_date);