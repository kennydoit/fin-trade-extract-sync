#!/usr/bin/env python3
"""
Daily sync for EARNINGS_CALL_TRANSCRIPT table from Snowflake to local PostgreSQL.
Reads from raw.pg_etl_watermarks to determine which symbols need updating.
Supports two update types:
1. FORWARD UPDATE: Pull only new records where quarter >= delta_start_date
2. FULL UPDATE: Pull all available records for the symbol
"""

import sys
from pathlib import Path

# Add parent directory to path so we can import from src
sys.path.insert(0, str(Path(__file__).parent.parent))

import time
from src.sync_engine.config import Config
from src.sync_engine.database import SnowflakeConnection, PostgreSQLConnection

class EarningsCallTranscriptsDailySync:
    """Daily syncer for EARNINGS_CALL_TRANSCRIPT table based on watermarks."""
    
    def __init__(self):
        self.config = Config()
        self.sf_connection = SnowflakeConnection(self.config)
        self.pg_connection = PostgreSQLConnection(self.config)
        self.table_name = 'EARNINGS_CALL_TRANSCRIPT'
    
    def get_snowflake_columns(self):
        """Get column names from Snowflake table."""
        
        with self.sf_connection.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(f"DESCRIBE TABLE RAW.{self.table_name}")
            columns = cursor.fetchall()
            return [col[0] for col in columns]
    
    def get_watermark_symbols(self):
        """Get symbols from pg_etl_watermarks that need updating."""
        
        print(f"   📋 Reading watermarks for {self.table_name}...")
        
        with self.pg_connection.get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT symbol, update_eligible, delta_start_date
                FROM raw.pg_etl_watermarks
                WHERE table_name = %s
                ORDER BY update_eligible, symbol
            """, (self.table_name,))
            
            watermarks = cursor.fetchall()
            
            if not watermarks:
                return None, None
            
            # Separate into FORWARD and FULL update groups
            forward_updates = [(symbol, delta_start_date) for symbol, update_type, delta_start_date 
                             in watermarks if update_type == 'FORWARD UPDATE']
            full_updates = [symbol for symbol, update_type, delta_start_date 
                          in watermarks if update_type == 'FULL UPDATE']
            
            return forward_updates, full_updates
    
    def sync_forward_updates(self, forward_updates, batch_size=100):
        """Sync forward updates - only new records since delta_start_date."""
        
        if not forward_updates:
            return True
        
        print(f"\n   🔄 FORWARD UPDATE: {len(forward_updates):,} symbols")
        print("-" * 50)
        
        try:
            # Get column names dynamically
            columns = self.get_snowflake_columns()
            
            with self.sf_connection.get_connection() as sf_conn, self.pg_connection.get_connection() as pg_conn:
                sf_cursor = sf_conn.cursor()
                pg_cursor = pg_conn.cursor()
                
                total_inserted = 0
                total_deleted = 0
                start_time = time.time()
                
                # Generate SELECT and INSERT statements
                select_columns = ", ".join(columns)
                insert_placeholders = ", ".join(["%s"] * len(columns))
                
                insert_sql = f"""
                    INSERT INTO raw.earnings_call_transcripts ({", ".join(col.lower() for col in columns)})
                    VALUES ({insert_placeholders})
                """
                
                # First, delete all records that will be updated (batch delete by symbol and date)
                # QUARTER is in YYYYQQ format, need to convert delta_start_date to comparable format
                print(f"   🗑️  Deleting existing records for update range...")
                for symbol, delta_start_date in forward_updates:
                    # Convert delta_start_date (YYYY-MM-DD) to YYYYQQ format for comparison
                    # Extract year and calculate quarter from month
                    year = delta_start_date.year
                    month = delta_start_date.month
                    quarter = ((month - 1) // 3) + 1
                    quarter_str = f"{year}Q{quarter}"
                    
                    delete_sql = """
                        DELETE FROM raw.earnings_call_transcripts
                        WHERE symbol = %s AND quarter >= %s
                    """
                    pg_cursor.execute(delete_sql, (symbol, quarter_str))
                    total_deleted += pg_cursor.rowcount
                
                pg_conn.commit()
                print(f"   ✅ Deleted {total_deleted:,} existing records")
                
                # Build a WHERE clause using IN for symbols and handle dates with CASE
                # This is much more efficient than 1000+ OR conditions
                symbols_list = ", ".join([f"'{symbol}'" for symbol, _ in forward_updates])
                
                # Build CASE statement for delta_start_date per symbol (convert to YYYYQQ format)
                case_conditions = []
                for symbol, delta_start_date in forward_updates:
                    year = delta_start_date.year
                    month = delta_start_date.month
                    quarter = ((month - 1) // 3) + 1
                    quarter_str = f"{year}Q{quarter}"
                    case_conditions.append(f"WHEN SYMBOL = '{symbol}' THEN '{quarter_str}'")
                
                case_statement = "\n                    ".join(case_conditions)
                
                # Fetch all new records in batches
                select_sql = f"""
                    SELECT {select_columns}
                    FROM RAW.EARNINGS_CALL_TRANSCRIPT
                    WHERE SYMBOL IN ({symbols_list})
                      AND QUARTER >= (
                        CASE 
                            {case_statement}
                        END
                      )
                    ORDER BY SYMBOL, QUARTER
                """
                
                print(f"   🔄 Executing query for {len(forward_updates)} symbols...")
                sf_cursor.execute(select_sql)
                print(f"   ✅ Query started, streaming records in batches of {batch_size:,}...")
                
                batch = []
                processed = 0
                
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
                        total_inserted += len(batch)
                        elapsed = time.time() - start_time
                        rate = processed / elapsed if elapsed > 0 else 0
                        
                        print(f"      📦 Processed {processed:,} records - {rate:.0f} records/sec")
                        batch = []
                
                # Insert remaining records
                if batch:
                    pg_cursor.executemany(insert_sql, batch)
                    pg_conn.commit()
                    total_inserted += len(batch)
                
                elapsed = time.time() - start_time
                rate = total_inserted / elapsed if elapsed > 0 else 0
                
                print(f"\n   ✅ Forward updates completed!")
                print(f"   📊 Total inserted: {total_inserted:,} records")
                print(f"   ⏱️  Time: {elapsed:.1f} seconds")
                print(f"   🚀 Rate: {rate:.0f} records/sec")
                
                return True
                
        except Exception as e:
            print(f"   ❌ Error during forward updates: {e}")
            return False
    
    def sync_full_updates(self, full_updates, batch_size=100):
        """Sync full updates - all records for specified symbols."""
        
        if not full_updates:
            return True
        
        print(f"\n   🔄 FULL UPDATE: {len(full_updates):,} symbols")
        print("-" * 50)
        
        try:
            # Get column names dynamically
            columns = self.get_snowflake_columns()
            
            with self.sf_connection.get_connection() as sf_conn, self.pg_connection.get_connection() as pg_conn:
                sf_cursor = sf_conn.cursor()
                pg_cursor = pg_conn.cursor()
                
                total_inserted = 0
                total_deleted = 0
                start_time = time.time()
                
                # Generate SELECT and INSERT statements
                select_columns = ", ".join(columns)
                insert_placeholders = ", ".join(["%s"] * len(columns))
                
                insert_sql = f"""
                    INSERT INTO raw.earnings_call_transcripts ({", ".join(col.lower() for col in columns)})
                    VALUES ({insert_placeholders})
                """
                
                # First, delete all existing records for these symbols (batch delete)
                print(f"   🗑️  Deleting existing records for {len(full_updates)} symbols...")
                
                # Build list of symbols for IN clause
                symbols_list = ", ".join([f"'{symbol}'" for symbol in full_updates])
                delete_sql = f"DELETE FROM raw.earnings_call_transcripts WHERE symbol IN ({symbols_list})"
                pg_cursor.execute(delete_sql)
                total_deleted = pg_cursor.rowcount
                pg_conn.commit()
                
                print(f"   ✅ Deleted {total_deleted:,} existing records")
                
                # Fetch all records for these symbols in batches
                select_sql = f"""
                    SELECT {select_columns}
                    FROM RAW.EARNINGS_CALL_TRANSCRIPT
                    WHERE SYMBOL IN ({symbols_list})
                    ORDER BY SYMBOL, QUARTER
                """
                
                print(f"   🔄 Executing query for {len(full_updates)} symbols...")
                sf_cursor.execute(select_sql)
                print(f"   ✅ Query started, streaming records in batches of {batch_size:,}...")
                
                batch = []
                processed = 0
                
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
                        total_inserted += len(batch)
                        elapsed = time.time() - start_time
                        rate = processed / elapsed if elapsed > 0 else 0
                        
                        print(f"      📦 Processed {processed:,} records - {rate:.0f} records/sec")
                        batch = []
                
                # Insert remaining records
                if batch:
                    pg_cursor.executemany(insert_sql, batch)
                    pg_conn.commit()
                    total_inserted += len(batch)
                
                elapsed = time.time() - start_time
                rate = total_inserted / elapsed if elapsed > 0 else 0
                
                print(f"\n   ✅ Full updates completed!")
                print(f"   📊 Total inserted: {total_inserted:,} records")
                print(f"   ⏱️  Time: {elapsed:.1f} seconds")
                print(f"   🚀 Rate: {rate:.0f} records/sec")
                
                return True
                
        except Exception as e:
            print(f"   ❌ Error during full updates: {e}")
            return False
    
    def sync(self):
        """Execute the daily sync process."""
        
        print("🔧 EARNINGS_CALL_TRANSCRIPT DAILY SYNC")
        print("=" * 50)
        
        start_time = time.time()
        
        # Get watermark symbols
        forward_updates, full_updates = self.get_watermark_symbols()
        
        if forward_updates is None and full_updates is None:
            print(f"   ℹ️  No Earnings Call Transcripts Records to Update")
            return True
        
        total_symbols = len(forward_updates) + len(full_updates)
        print(f"   📊 Symbols to update: {total_symbols:,}")
        print(f"      • Forward updates: {len(forward_updates):,}")
        print(f"      • Full updates: {len(full_updates):,}")
        
        # Sync forward updates
        if not self.sync_forward_updates(forward_updates):
            print(f"   ❌ Failed to sync forward updates")
            return False
        
        # Sync full updates
        if not self.sync_full_updates(full_updates):
            print(f"   ❌ Failed to sync full updates")
            return False
        
        elapsed = time.time() - start_time
        
        print(f"\n✅ EARNINGS_CALL_TRANSCRIPT DAILY SYNC COMPLETED!")
        print(f"   ⏱️  Total time: {elapsed:.1f} seconds")
        print(f"   📊 Symbols updated: {total_symbols:,}")
        
        return True

def main():
    """Main execution function."""
    syncer = EarningsCallTranscriptsDailySync()
    success = syncer.sync()
    
    if not success:
        exit(1)

if __name__ == "__main__":
    main()
