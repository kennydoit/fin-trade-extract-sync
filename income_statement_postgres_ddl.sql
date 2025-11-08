-- PostgreSQL DDL for RAW.INCOME_STATEMENT sync
-- All financial columns are nullable to handle various NULL patterns

CREATE SCHEMA IF NOT EXISTS raw;

DROP TABLE IF EXISTS raw.income_statement CASCADE;

CREATE TABLE raw.income_statement (
    symbol VARCHAR(20) NOT NULL,
    fiscal_date_ending DATE NOT NULL,
    period_type VARCHAR(20) NOT NULL,
    reported_currency VARCHAR(10),
    gross_profit NUMERIC(20,2),
    total_revenue NUMERIC(20,2),
    cost_of_revenue NUMERIC(20,2),
    cost_of_goods_and_services_sold NUMERIC(20,2),
    operating_income NUMERIC(20,2),
    selling_general_and_administrative NUMERIC(20,2),
    research_and_development NUMERIC(20,2),
    operating_expenses NUMERIC(20,2),
    investment_income_net NUMERIC(20,2),
    net_interest_income NUMERIC(20,2),
    interest_income NUMERIC(20,2),
    interest_expense NUMERIC(20,2),
    non_interest_income NUMERIC(20,2),
    other_non_operating_income NUMERIC(20,2),
    depreciation NUMERIC(20,2),
    depreciation_and_amortization NUMERIC(20,2),
    income_before_tax NUMERIC(20,2),
    income_tax_expense NUMERIC(20,2),
    interest_and_debt_expense NUMERIC(20,2),
    net_income_from_continuing_operations NUMERIC(20,2),
    comprehensive_income_net_of_tax NUMERIC(20,2),
    ebit NUMERIC(20,2),
    ebitda NUMERIC(20,2),
    net_income NUMERIC(20,2),
    symbol_id NUMERIC(38,0),
    load_date TIMESTAMP NOT NULL
);

-- Add indexes for performance
CREATE INDEX IF NOT EXISTS idx_income_statement_symbol ON raw.income_statement(symbol);
CREATE INDEX IF NOT EXISTS idx_income_statement_fiscal_date_ending ON raw.income_statement(fiscal_date_ending);
CREATE INDEX IF NOT EXISTS idx_income_statement_symbol_id ON raw.income_statement(symbol_id);
CREATE INDEX IF NOT EXISTS idx_income_statement_load_date ON raw.income_statement(load_date);
CREATE INDEX IF NOT EXISTS idx_income_statement_symbol_date ON raw.income_statement(symbol, fiscal_date_ending);
CREATE INDEX IF NOT EXISTS idx_income_statement_period_type ON raw.income_statement(period_type);