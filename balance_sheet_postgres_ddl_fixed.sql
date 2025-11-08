-- CORRECTED PostgreSQL DDL for RAW.BALANCE_SHEET sync
-- Allows NULLs where the source data actually has them

CREATE SCHEMA IF NOT EXISTS raw;

DROP TABLE IF EXISTS raw.balance_sheet CASCADE;

CREATE TABLE raw.balance_sheet (
    symbol VARCHAR(20) NOT NULL,
    fiscal_date_ending DATE NOT NULL,
    period_type VARCHAR(20) NOT NULL,
    reported_currency VARCHAR(10),
    total_assets NUMERIC(38,2),
    total_current_assets NUMERIC(38,2),
    cash_and_cash_equivalents NUMERIC(38,2),
    cash_and_short_term_investments NUMERIC(38,2),
    inventory NUMERIC(38,2),
    current_net_receivables NUMERIC(38,2),
    total_non_current_assets NUMERIC(38,2),
    property_plant_equipment NUMERIC(38,2),
    accumulated_depreciation_amortization_ppe NUMERIC(38,2),
    intangible_assets NUMERIC(38,2),
    goodwill NUMERIC(38,2),
    investments NUMERIC(38,2),
    long_term_investments NUMERIC(38,2),
    short_term_investments NUMERIC(38,2),
    other_current_assets NUMERIC(38,2),
    other_non_current_assets NUMERIC(38,2),
    total_liabilities NUMERIC(38,2),
    total_current_liabilities NUMERIC(38,2),
    current_accounts_payable NUMERIC(38,2),
    deferred_revenue NUMERIC(38,2),
    current_debt NUMERIC(38,2),
    short_term_debt NUMERIC(38,2),
    total_non_current_liabilities NUMERIC(38,2),
    capital_lease_obligations NUMERIC(38,2),
    long_term_debt NUMERIC(38,2),
    current_long_term_debt NUMERIC(38,2),
    long_term_debt_noncurrent NUMERIC(38,2),
    other_current_liabilities NUMERIC(38,2),
    other_non_current_liabilities NUMERIC(38,2),
    total_shareholder_equity NUMERIC(38,2),
    treasury_stock NUMERIC(38,2),
    retained_earnings NUMERIC(38,2),
    common_stock NUMERIC(38,2),
    common_stock_shares_outstanding NUMERIC(38,0),
    symbol_id NUMERIC(38,0),
    load_date TIMESTAMP NOT NULL
);

-- Add indexes for performance
CREATE INDEX IF NOT EXISTS idx_balance_sheet_symbol ON raw.balance_sheet(symbol);
CREATE INDEX IF NOT EXISTS idx_balance_sheet_fiscal_date_ending ON raw.balance_sheet(fiscal_date_ending);
CREATE INDEX IF NOT EXISTS idx_balance_sheet_symbol_id ON raw.balance_sheet(symbol_id);
CREATE INDEX IF NOT EXISTS idx_balance_sheet_load_date ON raw.balance_sheet(load_date);
CREATE INDEX IF NOT EXISTS idx_balance_sheet_symbol_date ON raw.balance_sheet(symbol, fiscal_date_ending);
