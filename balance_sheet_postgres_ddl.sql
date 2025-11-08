-- PostgreSQL DDL for RAW.BALANCE_SHEET sync
-- Generated automatically

CREATE SCHEMA IF NOT EXISTS raw;

DROP TABLE IF EXISTS raw.balance_sheet CASCADE;

CREATE TABLE raw.balance_sheet (
    symbol VARCHAR(20) NOT NULL,
    fiscal_date_ending DATE NOT NULL,
    period_type VARCHAR(20) NOT NULL,
    reported_currency VARCHAR(10) NOT NULL,
    total_assets NUMERIC(38,2) NOT NULL,
    total_current_assets NUMERIC(38,2) NOT NULL,
    cash_and_cash_equivalents NUMERIC(38,2) NOT NULL,
    cash_and_short_term_investments NUMERIC(38,2) NOT NULL,
    inventory NUMERIC(38,2) NOT NULL,
    current_net_receivables NUMERIC(38,2) NOT NULL,
    total_non_current_assets NUMERIC(38,2) NOT NULL,
    property_plant_equipment NUMERIC(38,2) NOT NULL,
    accumulated_depreciation_amortization_ppe NUMERIC(38,2) NOT NULL,
    intangible_assets NUMERIC(38,2) NOT NULL,
    goodwill NUMERIC(38,2) NOT NULL,
    investments NUMERIC(38,2) NOT NULL,
    long_term_investments NUMERIC(38,2) NOT NULL,
    short_term_investments NUMERIC(38,2) NOT NULL,
    other_current_assets NUMERIC(38,2) NOT NULL,
    other_non_current_assets NUMERIC(38,2) NOT NULL,
    total_liabilities NUMERIC(38,2) NOT NULL,
    total_current_liabilities NUMERIC(38,2) NOT NULL,
    current_accounts_payable NUMERIC(38,2) NOT NULL,
    deferred_revenue NUMERIC(38,2) NOT NULL,
    current_debt NUMERIC(38,2) NOT NULL,
    short_term_debt NUMERIC(38,2) NOT NULL,
    total_non_current_liabilities NUMERIC(38,2) NOT NULL,
    capital_lease_obligations NUMERIC(38,2) NOT NULL,
    long_term_debt NUMERIC(38,2) NOT NULL,
    current_long_term_debt NUMERIC(38,2) NOT NULL,
    long_term_debt_noncurrent NUMERIC(38,2) NOT NULL,
    other_current_liabilities NUMERIC(38,2) NOT NULL,
    other_non_current_liabilities NUMERIC(38,2) NOT NULL,
    total_shareholder_equity NUMERIC(38,2) NOT NULL,
    treasury_stock NUMERIC(38,2) NOT NULL,
    retained_earnings NUMERIC(38,2) NOT NULL,
    common_stock NUMERIC(38,2) NOT NULL,
    common_stock_shares_outstanding NUMERIC(38,0) NOT NULL,
    symbol_id NUMERIC(38,0) NOT NULL,
    load_date TIMESTAMP NOT NULL
);

-- Add indexes for performance
CREATE INDEX IF NOT EXISTS idx_balance_sheet_symbol ON raw.balance_sheet(symbol);
CREATE INDEX IF NOT EXISTS idx_balance_sheet_fiscal_date_ending ON raw.balance_sheet(fiscal_date_ending);
CREATE INDEX IF NOT EXISTS idx_balance_sheet_symbol_id ON raw.balance_sheet(symbol_id);
