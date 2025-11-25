-- Create pg_etl_watermarks as a copy of etl_watermarks
DROP TABLE IF EXISTS raw.pg_etl_watermarks;
CREATE TABLE raw.pg_etl_watermarks as

SELECT * FROM raw.etl_watermarks;

-- Add columns for calculated watermarks
ALTER TABLE raw.pg_etl_watermarks
    ADD COLUMN pg_first_fiscal_date DATE,
    ADD COLUMN pg_last_fiscal_date DATE,
    ADD COLUMN pg_record_count BIGINT;

-- Update for BALANCE_SHEET
UPDATE raw.pg_etl_watermarks w
SET
    pg_first_fiscal_date = sub.min_date,
    pg_last_fiscal_date = sub.max_date,
    pg_record_count = sub.cnt
FROM (
    SELECT symbol, MIN(fiscal_date_ending) AS min_date, MAX(fiscal_date_ending) AS max_date, COUNT(*) AS cnt
    FROM raw.balance_sheet
    GROUP BY symbol
) sub
WHERE w.table_name = 'BALANCE_SHEET' AND w.symbol = sub.symbol;

-- Update for CASH_FLOW
UPDATE raw.pg_etl_watermarks w
SET
    pg_first_fiscal_date = sub.min_date,
    pg_last_fiscal_date = sub.max_date,
    pg_record_count = sub.cnt
FROM (
    SELECT symbol, MIN(fiscal_date_ending) AS min_date, MAX(fiscal_date_ending) AS max_date, COUNT(*) AS cnt
    FROM raw.cash_flow
    GROUP BY symbol
) sub
WHERE w.table_name = 'CASH_FLOW' AND w.symbol = sub.symbol;

-- Update for INCOME_STATEMENT
UPDATE raw.pg_etl_watermarks w
SET
    pg_first_fiscal_date = sub.min_date,
    pg_last_fiscal_date = sub.max_date,
    pg_record_count = sub.cnt
FROM (
    SELECT symbol, MIN(fiscal_date_ending) AS min_date, MAX(fiscal_date_ending) AS max_date, COUNT(*) AS cnt
    FROM raw.income_statement
    GROUP BY symbol
) sub
WHERE w.table_name = 'INCOME_STATEMENT' AND w.symbol = sub.symbol;

-- Add helper column for converted quarter date (optional)
ALTER TABLE raw.pg_etl_watermarks ADD COLUMN pg_quarter_date DATE;

-- Update for EARNINGS_CALL_TRANSCRIPTS
UPDATE raw.pg_etl_watermarks w
SET
    pg_first_fiscal_date = sub.min_date,
    pg_last_fiscal_date = sub.max_date,
    pg_record_count = sub.cnt
FROM (
    SELECT
        symbol,
        MIN(
            TO_DATE(
                LEFT(quarter, 4) || '-' ||
                CASE RIGHT(quarter, 2)
                    WHEN 'Q1' THEN '03-31'
                    WHEN 'Q2' THEN '06-30'
                    WHEN 'Q3' THEN '09-30'
                    WHEN 'Q4' THEN '12-31'
                END,
                'YYYY-MM-DD'
            )
        ) AS min_date,
        MAX(
            TO_DATE(
                LEFT(quarter, 4) || '-' ||
                CASE RIGHT(quarter, 2)
                    WHEN 'Q1' THEN '03-31'
                    WHEN 'Q2' THEN '06-30'
                    WHEN 'Q3' THEN '09-30'
                    WHEN 'Q4' THEN '12-31'
                END,
                'YYYY-MM-DD'
            )
        ) AS max_date,
        COUNT(*) AS cnt
    FROM raw.earnings_call_transcript
    WHERE quarter ~ '^[0-9]{4}Q[1-4]$'
    GROUP BY symbol
) sub
WHERE w.table_name = 'EARNINGS_CALL_TRANSCRIPT'
  AND w.symbol = sub.symbol;

-- Update for TIME_SERIES_DAILY_ADJUSTED
UPDATE raw.pg_etl_watermarks w
SET
    pg_first_fiscal_date = sub.min_date,
    pg_last_fiscal_date = sub.max_date,
    pg_record_count = sub.cnt
FROM (
    SELECT symbol, MIN(date) AS min_date, MAX(date) AS max_date, COUNT(*) AS cnt
    FROM raw.time_series_daily_adjusted
    GROUP BY symbol
) sub
WHERE w.table_name = 'TIME_SERIES_DAILY_ADJUSTED' AND w.symbol = sub.symbol;

-- Update for INSIDER_TRANSACTIONS
UPDATE raw.pg_etl_watermarks w
SET
    pg_first_fiscal_date = sub.min_date,
    pg_last_fiscal_date = sub.max_date,
    pg_record_count = sub.cnt
FROM (
    SELECT symbol, MIN(transaction_date) AS min_date, MAX(transaction_date) AS max_date, COUNT(*) AS cnt
    FROM raw.insider_transactions
    GROUP BY symbol
) sub
WHERE w.table_name = 'INSIDER_TRANSACTIONS' AND w.symbol = sub.symbol;

-- Add columns for update eligibility and delta start
ALTER TABLE raw.pg_etl_watermarks
    ADD COLUMN update_eligible TEXT,
    ADD COLUMN delta_start_date DATE;

UPDATE raw.pg_etl_watermarks w
SET
    update_eligible = CASE
        WHEN w.first_fiscal_date = w.pg_first_fiscal_date
          AND w.pg_last_fiscal_date IS NOT NULL
          AND w.last_fiscal_date > w.pg_last_fiscal_date
        THEN 'FORWARD UPDATE'
        ELSE NULL
    END,
    delta_start_date = CASE
        WHEN w.first_fiscal_date = w.pg_first_fiscal_date
          AND w.pg_last_fiscal_date IS NOT NULL
          AND w.last_fiscal_date > w.pg_last_fiscal_date
        THEN w.pg_last_fiscal_date
        ELSE NULL
    END;

-- Set update_eligible to 'FULL UPDATE' if FIRST_FISCAL_DATE and LAST_FISCAL_DATE are not null, and PG_FIRST_FISCAL_DATE and PG_LAST_FISCAL_DATE are null
UPDATE raw.pg_etl_watermarks w
SET update_eligible = 'FULL UPDATE'
WHERE w.first_fiscal_date IS NOT NULL
    AND w.last_fiscal_date IS NOT NULL
    AND w.pg_first_fiscal_date IS NULL
    AND w.pg_last_fiscal_date IS NULL;

DELETE
FROM raw.pg_etl_watermarks
WHERE update_eligible IS NULL;
