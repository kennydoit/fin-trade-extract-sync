-- PostgreSQL DDL for RAW.CASH_FLOW sync
-- Generated from actual Snowflake column names
-- All financial columns are nullable to handle various NULL patterns

CREATE SCHEMA IF NOT EXISTS raw;

DROP TABLE IF EXISTS raw.cash_flow CASCADE;

CREATE TABLE raw.cash_flow (
    symbol VARCHAR(20) NOT NULL,
    fiscal_date_ending DATE NOT NULL,
    period_type VARCHAR(20) NOT NULL,
    reported_currency VARCHAR(10),
    operating_cashflow NUMERIC(38,2),
    payments_for_operating_activities NUMERIC(38,2),
    proceeds_from_operating_activities NUMERIC(38,2),
    change_in_operating_liabilities NUMERIC(38,2),
    change_in_operating_assets NUMERIC(38,2),
    depreciation_depletion_and_amortization NUMERIC(38,2),
    capital_expenditures NUMERIC(38,2),
    change_in_receivables NUMERIC(38,2),
    change_in_inventory NUMERIC(38,2),
    profit_loss NUMERIC(38,2),
    cashflow_from_investment NUMERIC(38,2),
    proceeds_from_sale_of_long_term_investments NUMERIC(38,2),
    payments_for_acquisition_of_long_term_investments NUMERIC(38,2),
    proceeds_from_sale_of_ppe NUMERIC(38,2),
    cashflow_from_financing NUMERIC(38,2),
    proceeds_from_repurchase_of_equity NUMERIC(38,2),
    proceeds_from_issuance_of_long_term_debt NUMERIC(38,2),
    proceeds_from_issuance_of_common_stock NUMERIC(38,2),
    proceeds_from_repayments_of_short_term_debt NUMERIC(38,2),
    payments_for_repurchase_of_common_stock NUMERIC(38,2),
    payments_for_repurchase_of_preferred_stock NUMERIC(38,2),
    dividend_payout NUMERIC(38,2),
    dividend_payout_common_stock NUMERIC(38,2),
    dividend_payout_preferred_stock NUMERIC(38,2),
    change_in_cash_and_cash_equivalents NUMERIC(38,2),
    change_in_exchange_rate NUMERIC(38,2),
    net_income NUMERIC(38,2),
    symbol_id NUMERIC(38,0),
    load_date DATE
);

-- Add indexes for performance
CREATE INDEX IF NOT EXISTS idx_cash_flow_symbol ON raw.cash_flow(symbol);
CREATE INDEX IF NOT EXISTS idx_cash_flow_fiscal_date_ending ON raw.cash_flow(fiscal_date_ending);
CREATE INDEX IF NOT EXISTS idx_cash_flow_symbol_id ON raw.cash_flow(symbol_id);
CREATE INDEX IF NOT EXISTS idx_cash_flow_load_date ON raw.cash_flow(load_date);
CREATE INDEX IF NOT EXISTS idx_cash_flow_symbol_date ON raw.cash_flow(symbol, fiscal_date_ending);
CREATE INDEX IF NOT EXISTS idx_cash_flow_period_type ON raw.cash_flow(period_type);