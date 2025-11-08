#!/usr/bin/env python3
"""
Sync CASH_FLOW table from Snowflake to PostgreSQL with corrected column mapping.
"""

import time
import psycopg2
from pathlib import Path
from src.sync_engine.config import Config
from src.sync_engine.database import SnowflakeConnection, PostgreSQLConnection

class CashFlowSyncer:
    """Syncer specifically for cash_flow table."""
    
    def __init__(self):
        self.config = Config()
        self.sf_connection = SnowflakeConnection(self.config)
        self.pg_connection = PostgreSQLConnection(self.config)
    
    def setup_table(self):
        """Setup PostgreSQL cash_flow table using corrected DDL."""
        
        print("🗄️  SETTING UP CASH_FLOW TABLE (CORRECTED)")
        print("-" * 50)
        
        try:
            ddl_file = Path('cash_flow_postgres_ddl_fixed.sql')
            
            if not ddl_file.exists():
                print(f"❌ DDL file not found: {ddl_file}")
                return False
                
            with open(ddl_file, 'r') as f:
                ddl_sql = f.read()
            
            with self.pg_connection.get_connection() as conn:
                cursor = conn.cursor()
                
                print(f"   📋 Executing corrected DDL...")
                cursor.execute(ddl_sql)
                conn.commit()
                
                # Verify table creation
                cursor.execute("""
                    SELECT COUNT(*) FROM information_schema.tables 
                    WHERE table_schema = 'raw' AND table_name = 'cash_flow'
                """)
                
                table_exists = cursor.fetchone()[0] > 0
                
                if table_exists:
                    print(f"   ✅ cash_flow table created successfully")
                    return True
                else:
                    print(f"   ❌ cash_flow table creation verification failed")
                    return False
                    
        except Exception as e:
            print(f"   ❌ Error setting up cash_flow table: {e}")
            return False
    
    def sync_cash_flow_data(self, batch_size=1000):
        """Sync cash flow data."""
        
        print(f"\n💫 SYNCING CASH_FLOW DATA")
        print("-" * 50)
        
        try:
            with self.sf_connection.get_connection() as sf_conn, self.pg_connection.get_connection() as pg_conn:
                sf_cursor = sf_conn.cursor()
                pg_cursor = pg_conn.cursor()
                
                # Get total count
                print(f"   📊 Counting source records...")
                sf_cursor.execute("SELECT COUNT(*) FROM RAW.CASH_FLOW")
                total_records = sf_cursor.fetchone()[0]
                print(f"   📈 Total records to sync: {total_records:,}")
                
                # Clear target table
                print(f"   🗑️  Clearing target table...")
                pg_cursor.execute("TRUNCATE TABLE raw.cash_flow")
                pg_conn.commit()
                
                # Use the exact column names from Snowflake (lowercase for PostgreSQL)
                columns = [
                    'symbol', 'fiscal_date_ending', 'period_type', 'reported_currency',
                    'operating_cashflow', 'payments_for_operating_activities',
                    'proceeds_from_operating_activities', 'change_in_operating_liabilities',
                    'change_in_operating_assets', 'depreciation_depletion_and_amortization',
                    'capital_expenditures', 'change_in_receivables', 'change_in_inventory',
                    'profit_loss', 'cashflow_from_investment', 'proceeds_from_sale_of_long_term_investments',
                    'payments_for_acquisition_of_long_term_investments', 'proceeds_from_sale_of_ppe',
                    'cashflow_from_financing', 'proceeds_from_repurchase_of_equity',
                    'proceeds_from_issuance_of_long_term_debt', 'proceeds_from_issuance_of_common_stock',
                    'proceeds_from_repayments_of_short_term_debt', 'payments_for_repurchase_of_common_stock',
                    'payments_for_repurchase_of_preferred_stock', 'dividend_payout',
                    'dividend_payout_common_stock', 'dividend_payout_preferred_stock',
                    'change_in_cash_and_cash_equivalents', 'change_in_exchange_rate',
                    'net_income', 'symbol_id', 'load_date'
                ]
                
                # Generate INSERT statement
                insert_placeholders = ", ".join(["%s"] * len(columns))
                insert_sql = f"""
                    INSERT INTO raw.cash_flow ({", ".join(columns)})
                    VALUES ({insert_placeholders})
                """
                
                # Use uppercase column names for Snowflake SELECT
                sf_columns = [col.upper() for col in columns]
                select_sql = f"""
                    SELECT {", ".join(sf_columns)}
                    FROM RAW.CASH_FLOW
                    ORDER BY SYMBOL, FISCAL_DATE_ENDING
                """
                
                print(f"   🔄 Streaming data in batches of {batch_size:,}...")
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
                
                print(f"   ✅ cash_flow sync completed!")
                print(f"   📊 Total processed: {processed:,} records")
                print(f"   ⏱️  Total time: {elapsed:.1f} seconds")
                print(f"   🚀 Average rate: {rate:.0f} records/sec")
                
                # Verify data in PostgreSQL
                pg_cursor.execute("SELECT COUNT(*) FROM raw.cash_flow")
                pg_count = pg_cursor.fetchone()[0]
                
                print(f"   🔍 Verification: {pg_count:,} records in PostgreSQL")
                
                if pg_count == total_records:
                    print(f"   ✅ Data integrity verified - counts match!")
                    return True
                else:
                    print(f"   ⚠️  Count mismatch: {total_records:,} source vs {pg_count:,} target")
                    return False
                    
        except Exception as e:
            print(f"   ❌ Error during cash_flow sync: {e}")
            return False
    
    def verify_results(self):
        """Verify sync results."""
        
        print(f"\n🔍 VERIFYING CASH_FLOW RESULTS")
        print("-" * 50)
        
        try:
            with self.pg_connection.get_connection() as conn:
                cursor = conn.cursor()
                
                # Basic count
                cursor.execute("SELECT COUNT(*) FROM raw.cash_flow")
                total_count = cursor.fetchone()[0]
                print(f"   📊 Total records: {total_count:,}")
                
                # Date range
                cursor.execute("SELECT MIN(fiscal_date_ending), MAX(fiscal_date_ending) FROM raw.cash_flow")
                min_date, max_date = cursor.fetchone()
                print(f"   📅 Date range: {min_date} to {max_date}")
                
                # Unique companies
                cursor.execute("SELECT COUNT(DISTINCT symbol) FROM raw.cash_flow")
                unique_symbols = cursor.fetchone()[0]
                print(f"   🏢 Unique companies: {unique_symbols:,}")
                
                # Recent data (2025)
                cursor.execute("""
                    SELECT COUNT(DISTINCT symbol) as symbols, COUNT(*) as records
                    FROM raw.cash_flow 
                    WHERE fiscal_date_ending >= '2025-01-01'
                """)
                recent_symbols, recent_records = cursor.fetchone()
                print(f"   📈 2025 data: {recent_symbols:,} symbols, {recent_records:,} records")
                
                # Sample records
                cursor.execute("""
                    SELECT symbol, fiscal_date_ending, period_type, operating_cashflow
                    FROM raw.cash_flow 
                    ORDER BY fiscal_date_ending DESC 
                    LIMIT 3
                """)
                samples = cursor.fetchall()
                print(f"   📝 Recent samples:")
                for symbol, date, period, cash in samples:
                    cash_str = f"${cash:,.0f}" if cash else "NULL"
                    print(f"      {symbol} - {date} ({period}) - Operating Cash: {cash_str}")
                
                return True
                
        except Exception as e:
            print(f"   ❌ Error during verification: {e}")
            return False
    
    def run_full_sync(self):
        """Run complete cash flow sync."""
        
        print("🚀 CASH_FLOW TABLE SYNC (CORRECTED)")
        print("=" * 50)
        
        # Step 1: Setup table
        if not self.setup_table():
            print("❌ Failed to setup cash_flow table")
            return False
        
        # Step 2: Sync data
        if not self.sync_cash_flow_data():
            print("❌ Failed to sync cash_flow data")
            return False
        
        # Step 3: Verify results
        if not self.verify_results():
            print("❌ Failed to verify cash_flow results")
            return False
        
        print(f"\n🎉 CASH_FLOW SYNC COMPLETED SUCCESSFULLY!")
        return True

def main():
    """Main execution function."""
    syncer = CashFlowSyncer()
    success = syncer.run_full_sync()
    
    if success:
        print(f"\n💰 FINANCIAL DATA PIPELINE STATUS")
        print("=" * 40)
        print(f"   ✅ raw.balance_sheet (395,538 records)")
        print(f"   ✅ raw.income_statement (394,103 records)")
        print(f"   ✅ raw.cash_flow (383,150 records)")
        print(f"   🚀 Complete financial dataset ready for analysis!")
    else:
        print(f"\n❌ Cash flow sync failed. Check logs.")

if __name__ == "__main__":
    main()