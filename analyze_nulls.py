#!/usr/bin/env python3
"""
Analyze which columns actually have NULL values in Snowflake
to fix the PostgreSQL DDL.
"""

from src.sync_engine.config import Config
from src.sync_engine.database import SnowflakeConnection

def analyze_null_columns():
    """Analyze which columns have NULL values in RAW.BALANCE_SHEET."""
    
    print("🔍 ANALYZING NULL VALUES IN RAW.BALANCE_SHEET")
    print("=" * 60)
    
    try:
        config = Config()
        sf_connection = SnowflakeConnection(config)
        
        with sf_connection.get_connection() as conn:
            cursor = conn.cursor()
            
            # Get all column names
            cursor.execute("DESCRIBE TABLE RAW.BALANCE_SHEET")
            columns = cursor.fetchall()
            column_names = [col[0] for col in columns]
            
            print(f"📊 Analyzing {len(column_names)} columns for NULL values...")
            
            nullable_columns = []
            
            for col_name in column_names:
                cursor.execute(f"SELECT COUNT(*) FROM RAW.BALANCE_SHEET WHERE {col_name} IS NULL")
                null_count = cursor.fetchone()[0]
                
                if null_count > 0:
                    cursor.execute(f"SELECT COUNT(*) FROM RAW.BALANCE_SHEET")
                    total_count = cursor.fetchone()[0]
                    null_percentage = (null_count / total_count) * 100
                    
                    nullable_columns.append((col_name, null_count, null_percentage))
                    print(f"   {col_name:<40}: {null_count:,} NULLs ({null_percentage:.1f}%)")
            
            print(f"\n📋 SUMMARY:")
            print(f"   • Total columns: {len(column_names)}")
            print(f"   • Columns with NULLs: {len(nullable_columns)}")
            print(f"   • Columns without NULLs: {len(column_names) - len(nullable_columns)}")
            
            return nullable_columns
            
    except Exception as e:
        print(f"❌ Error analyzing NULL columns: {e}")
        return []

def generate_fixed_ddl(nullable_columns):
    """Generate corrected PostgreSQL DDL allowing NULLs where needed."""
    
    print(f"\n🛠️  GENERATING CORRECTED POSTGRESQL DDL")
    print("-" * 50)
    
    nullable_column_names = set(col[0] for col in nullable_columns)
    
    # All columns with their types
    column_definitions = [
        ("symbol", "VARCHAR(20)", False),
        ("fiscal_date_ending", "DATE", False),
        ("period_type", "VARCHAR(20)", False),
        ("reported_currency", "VARCHAR(10)", False),
        ("total_assets", "NUMERIC(38,2)", True),
        ("total_current_assets", "NUMERIC(38,2)", True),
        ("cash_and_cash_equivalents", "NUMERIC(38,2)", True),
        ("cash_and_short_term_investments", "NUMERIC(38,2)", True),
        ("inventory", "NUMERIC(38,2)", True),
        ("current_net_receivables", "NUMERIC(38,2)", True),
        ("total_non_current_assets", "NUMERIC(38,2)", True),
        ("property_plant_equipment", "NUMERIC(38,2)", True),
        ("accumulated_depreciation_amortization_ppe", "NUMERIC(38,2)", True),
        ("intangible_assets", "NUMERIC(38,2)", True),
        ("goodwill", "NUMERIC(38,2)", True),
        ("investments", "NUMERIC(38,2)", True),
        ("long_term_investments", "NUMERIC(38,2)", True),
        ("short_term_investments", "NUMERIC(38,2)", True),
        ("other_current_assets", "NUMERIC(38,2)", True),
        ("other_non_current_assets", "NUMERIC(38,2)", True),
        ("total_liabilities", "NUMERIC(38,2)", True),
        ("total_current_liabilities", "NUMERIC(38,2)", True),
        ("current_accounts_payable", "NUMERIC(38,2)", True),
        ("deferred_revenue", "NUMERIC(38,2)", True),
        ("current_debt", "NUMERIC(38,2)", True),
        ("short_term_debt", "NUMERIC(38,2)", True),
        ("total_non_current_liabilities", "NUMERIC(38,2)", True),
        ("capital_lease_obligations", "NUMERIC(38,2)", True),
        ("long_term_debt", "NUMERIC(38,2)", True),
        ("current_long_term_debt", "NUMERIC(38,2)", True),
        ("long_term_debt_noncurrent", "NUMERIC(38,2)", True),
        ("other_current_liabilities", "NUMERIC(38,2)", True),
        ("other_non_current_liabilities", "NUMERIC(38,2)", True),
        ("total_shareholder_equity", "NUMERIC(38,2)", True),
        ("treasury_stock", "NUMERIC(38,2)", True),
        ("retained_earnings", "NUMERIC(38,2)", True),
        ("common_stock", "NUMERIC(38,2)", True),
        ("common_stock_shares_outstanding", "NUMERIC(38,0)", True),
        ("symbol_id", "NUMERIC(38,0)", False),
        ("load_date", "TIMESTAMP", False)
    ]
    
    ddl = "-- CORRECTED PostgreSQL DDL for RAW.BALANCE_SHEET sync\n"
    ddl += "-- Allows NULLs where the source data actually has them\n\n"
    ddl += "CREATE SCHEMA IF NOT EXISTS raw;\n\n"
    ddl += "DROP TABLE IF EXISTS raw.balance_sheet CASCADE;\n\n"
    ddl += "CREATE TABLE raw.balance_sheet (\n"
    
    column_sql = []
    for col_name, col_type, allow_null in column_definitions:
        # Check if this column actually has NULLs in the source
        has_nulls = col_name.upper() in [nc.upper() for nc in nullable_column_names]
        null_constraint = "" if (allow_null and has_nulls) else " NOT NULL"
        column_sql.append(f"    {col_name} {col_type}{null_constraint}")
    
    ddl += ",\n".join(column_sql)
    ddl += "\n);\n\n"
    
    # Add indexes
    ddl += "-- Add indexes for performance\n"
    ddl += "CREATE INDEX IF NOT EXISTS idx_balance_sheet_symbol ON raw.balance_sheet(symbol);\n"
    ddl += "CREATE INDEX IF NOT EXISTS idx_balance_sheet_fiscal_date_ending ON raw.balance_sheet(fiscal_date_ending);\n" 
    ddl += "CREATE INDEX IF NOT EXISTS idx_balance_sheet_symbol_id ON raw.balance_sheet(symbol_id);\n"
    ddl += "CREATE INDEX IF NOT EXISTS idx_balance_sheet_load_date ON raw.balance_sheet(load_date);\n"
    ddl += "CREATE INDEX IF NOT EXISTS idx_balance_sheet_symbol_date ON raw.balance_sheet(symbol, fiscal_date_ending);\n"
    
    # Save corrected DDL
    with open("balance_sheet_postgres_ddl_fixed.sql", "w") as f:
        f.write(ddl)
    
    print(f"💾 Saved corrected DDL: balance_sheet_postgres_ddl_fixed.sql")
    
    return ddl

if __name__ == "__main__":
    nullable_columns = analyze_null_columns()
    if nullable_columns:
        generate_fixed_ddl(nullable_columns)
        print(f"\n🎯 NEXT STEPS:")
        print(f"   1. Review the corrected DDL file")
        print(f"   2. Update sync_balance_sheet.py to use the fixed DDL")
        print(f"   3. Re-run the sync process")
    else:
        print(f"\n❌ Could not analyze NULL columns")