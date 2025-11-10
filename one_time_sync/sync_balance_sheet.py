#!/usr/bin/env python3
"""
Simple RAW.BALANCE_SHEET sync script.
Syncs data from Snowflake RAW.BALANCE_SHEET to PostgreSQL raw.balance_sheet.
"""

import time
import psycopg2
from pathlib import Path
from src.sync_engine.config import Config
from src.sync_engine.database import SnowflakeConnection, PostgreSQLConnection

def setup_postgresql_table():
    """Create the PostgreSQL table using our generated DDL."""
    
    print("🗄️  SETTING UP POSTGRESQL TABLE")
    print("-" * 40)
    
    try:
        config = Config()
        pg_connection = PostgreSQLConnection(config)
        
        # Read the simple DDL file that handles all NULLs
        ddl_file = Path("balance_sheet_postgres_ddl_simple.sql")
        if not ddl_file.exists():
            print(f"❌ Simple DDL file not found: {ddl_file}")
            return False
            
        with open(ddl_file, 'r') as f:
            ddl_sql = f.read()
        
        with pg_connection.get_connection() as conn:
            cursor = conn.cursor()
            
            print("   📋 Executing DDL...")
            cursor.execute(ddl_sql)
            conn.commit()
            
            # Verify table creation
            cursor.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema = 'raw' AND table_name = 'balance_sheet'")
            table_exists = cursor.fetchone()[0] > 0
            
            if table_exists:
                print("   ✅ PostgreSQL table created successfully")
                return True
            else:
                print("   ❌ Table creation verification failed")
                return False
                
    except Exception as e:
        print(f"   ❌ Error setting up PostgreSQL table: {e}")
        return False

def sync_balance_sheet_data(batch_size=1000):
    """Sync balance sheet data from Snowflake to PostgreSQL."""
    
    print(f"\n💫 SYNCING BALANCE SHEET DATA")
    print("-" * 40)
    
    try:
        config = Config()
        sf_connection = SnowflakeConnection(config)
        pg_connection = PostgreSQLConnection(config)
        
        with sf_connection.get_connection() as sf_conn, pg_connection.get_connection() as pg_conn:
            sf_cursor = sf_conn.cursor()
            pg_cursor = pg_conn.cursor()
            
            # First, get total count for progress tracking
            print("   📊 Counting source records...")
            sf_cursor.execute("SELECT COUNT(*) FROM RAW.BALANCE_SHEET")
            total_records = sf_cursor.fetchone()[0]
            print(f"   📈 Total records to sync: {total_records:,}")
            
            # Clear target table
            print("   🗑️  Clearing target table...")
            pg_cursor.execute("TRUNCATE TABLE raw.balance_sheet")
            pg_conn.commit()
            
            # Prepare insert statement
            insert_sql = """
                INSERT INTO raw.balance_sheet (
                    symbol, fiscal_date_ending, period_type, reported_currency,
                    total_assets, total_current_assets, cash_and_cash_equivalents,
                    cash_and_short_term_investments, inventory, current_net_receivables,
                    total_non_current_assets, property_plant_equipment,
                    accumulated_depreciation_amortization_ppe, intangible_assets,
                    goodwill, investments, long_term_investments, short_term_investments,
                    other_current_assets, other_non_current_assets, total_liabilities,
                    total_current_liabilities, current_accounts_payable, deferred_revenue,
                    current_debt, short_term_debt, total_non_current_liabilities,
                    capital_lease_obligations, long_term_debt, current_long_term_debt,
                    long_term_debt_noncurrent, other_current_liabilities,
                    other_non_current_liabilities, total_shareholder_equity,
                    treasury_stock, retained_earnings, common_stock,
                    common_stock_shares_outstanding, symbol_id, load_date
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                )
            """
            
            # Stream data in batches
            print(f"   🔄 Streaming data in batches of {batch_size:,}...")
            
            # Query all data from Snowflake
            select_sql = """
                SELECT 
                    SYMBOL, FISCAL_DATE_ENDING, PERIOD_TYPE, REPORTED_CURRENCY,
                    TOTAL_ASSETS, TOTAL_CURRENT_ASSETS, CASH_AND_CASH_EQUIVALENTS,
                    CASH_AND_SHORT_TERM_INVESTMENTS, INVENTORY, CURRENT_NET_RECEIVABLES,
                    TOTAL_NON_CURRENT_ASSETS, PROPERTY_PLANT_EQUIPMENT,
                    ACCUMULATED_DEPRECIATION_AMORTIZATION_PPE, INTANGIBLE_ASSETS,
                    GOODWILL, INVESTMENTS, LONG_TERM_INVESTMENTS, SHORT_TERM_INVESTMENTS,
                    OTHER_CURRENT_ASSETS, OTHER_NON_CURRENT_ASSETS, TOTAL_LIABILITIES,
                    TOTAL_CURRENT_LIABILITIES, CURRENT_ACCOUNTS_PAYABLE, DEFERRED_REVENUE,
                    CURRENT_DEBT, SHORT_TERM_DEBT, TOTAL_NON_CURRENT_LIABILITIES,
                    CAPITAL_LEASE_OBLIGATIONS, LONG_TERM_DEBT, CURRENT_LONG_TERM_DEBT,
                    LONG_TERM_DEBT_NONCURRENT, OTHER_CURRENT_LIABILITIES,
                    OTHER_NON_CURRENT_LIABILITIES, TOTAL_SHAREHOLDER_EQUITY,
                    TREASURY_STOCK, RETAINED_EARNINGS, COMMON_STOCK,
                    COMMON_STOCK_SHARES_OUTSTANDING, SYMBOL_ID, LOAD_DATE
                FROM RAW.BALANCE_SHEET
                ORDER BY SYMBOL, FISCAL_DATE_ENDING
            """
            
            sf_cursor.execute(select_sql)
            
            batch = []
            processed = 0
            start_time = time.time()
            
            while True:
                rows = sf_cursor.fetchmany(batch_size)
                if not rows:
                    break
                
                batch.extend(rows)
                
                if len(batch) >= batch_size:
                    # Insert batch
                    pg_cursor.executemany(insert_sql, batch)
                    pg_conn.commit()
                    
                    processed += len(batch)
                    elapsed = time.time() - start_time
                    rate = processed / elapsed if elapsed > 0 else 0
                    progress = (processed / total_records) * 100
                    
                    print(f"   📦 Processed {processed:,}/{total_records:,} records ({progress:.1f}%) - {rate:.0f} records/sec")
                    batch = []
            
            # Insert remaining records
            if batch:
                pg_cursor.executemany(insert_sql, batch)
                pg_conn.commit()
                processed += len(batch)
            
            # Final statistics
            elapsed = time.time() - start_time
            rate = processed / elapsed if elapsed > 0 else 0
            
            print(f"   ✅ Sync completed!")
            print(f"   📊 Total processed: {processed:,} records")
            print(f"   ⏱️  Total time: {elapsed:.1f} seconds")
            print(f"   🚀 Average rate: {rate:.0f} records/sec")
            
            # Verify data in PostgreSQL
            pg_cursor.execute("SELECT COUNT(*) FROM raw.balance_sheet")
            pg_count = pg_cursor.fetchone()[0]
            
            print(f"   🔍 Verification: {pg_count:,} records in PostgreSQL")
            
            if pg_count == total_records:
                print(f"   ✅ Data integrity verified - counts match!")
                return True
            else:
                print(f"   ⚠️  Count mismatch: {total_records:,} source vs {pg_count:,} target")
                return False
                
    except Exception as e:
        print(f"   ❌ Error during sync: {e}")
        return False

def verify_sync_results():
    """Verify the sync results with some sample queries."""
    
    print(f"\n🔍 VERIFYING SYNC RESULTS")
    print("-" * 40)
    
    try:
        config = Config()
        pg_connection = PostgreSQLConnection(config)
        
        with pg_connection.get_connection() as conn:
            cursor = conn.cursor()
            
            # Basic count
            cursor.execute("SELECT COUNT(*) FROM raw.balance_sheet")
            total_count = cursor.fetchone()[0]
            print(f"   📊 Total records: {total_count:,}")
            
            # Date range
            cursor.execute("SELECT MIN(fiscal_date_ending), MAX(fiscal_date_ending) FROM raw.balance_sheet")
            min_date, max_date = cursor.fetchone()
            print(f"   📅 Date range: {min_date} to {max_date}")
            
            # Top companies by total assets
            cursor.execute("""
                SELECT symbol, fiscal_date_ending, total_assets 
                FROM raw.balance_sheet 
                WHERE period_type = 'quarterly'
                ORDER BY total_assets DESC 
                LIMIT 5
            """)
            top_companies = cursor.fetchall()
            
            print(f"   🏆 Top 5 companies by total assets:")
            for symbol, date, assets in top_companies:
                print(f"      {symbol}: ${assets:,.0f} ({date})")
            
            # Recent data
            cursor.execute("""
                SELECT COUNT(DISTINCT symbol) as unique_symbols,
                       COUNT(*) as total_records
                FROM raw.balance_sheet 
                WHERE fiscal_date_ending >= '2025-01-01'
            """)
            recent_symbols, recent_records = cursor.fetchone()
            print(f"   📈 2025 data: {recent_symbols:,} symbols, {recent_records:,} records")
            
            return True
            
    except Exception as e:
        print(f"   ❌ Error during verification: {e}")
        return False

def main():
    """Main sync process for RAW.BALANCE_SHEET."""
    
    print("🎯 RAW.BALANCE_SHEET SYNC PROCESS")
    print("=" * 50)
    
    # Step 1: Setup PostgreSQL table
    if not setup_postgresql_table():
        print("❌ Failed to setup PostgreSQL table. Aborting.")
        return
    
    # Step 2: Sync data
    if not sync_balance_sheet_data():
        print("❌ Failed to sync data. Check logs for details.")
        return
    
    # Step 3: Verify results
    if not verify_sync_results():
        print("❌ Failed to verify sync results.")
        return
    
    print(f"\n🎉 BALANCE SHEET SYNC COMPLETED SUCCESSFULLY!")
    print("   ✅ PostgreSQL table created")
    print("   ✅ Data synced from Snowflake")
    print("   ✅ Results verified")
    print("   🚀 Ready for analysis and reporting!")

if __name__ == "__main__":
    main()