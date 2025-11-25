#!/usr/bin/env python3
"""
Daily sync for TIME_SERIES_DAILY_ADJUSTED table from Snowflake to local PostgreSQL.
Reads from raw.pg_etl_watermarks to determine which symbols need updating.
Supports two update types:
1. FORWARD UPDATE: Pull only new records where date >= delta_start_date
2. FULL UPDATE: Pull all available records for the symbol
"""

import sys
from pathlib import Path

# Add parent directory to path so we can import from src
sys.path.insert(0, str(Path(__file__).parent.parent))

import time
from src.sync_engine.config import Config
from src.sync_engine.database import SnowflakeConnection, PostgreSQLConnection

class TimeSeriesDailySync:
    """Daily syncer for TIME_SERIES_DAILY_ADJUSTED table based on watermarks."""
    
    def __init__(self):
        self.config = Config()
        self.sf_connection = SnowflakeConnection(self.config)
        self.pg_connection = PostgreSQLConnection(self.config)
        self.table_name = 'TIME_SERIES_DAILY_ADJUSTED'
    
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
    
    def sync_forward_updates(self, forward_updates, batch_size=100, symbol_batch_size=500):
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
                    INSERT INTO raw.time_series_daily_adjusted ({", ".join(col.lower() for col in columns)})
                    VALUES ({insert_placeholders})
                """
                
                # First, delete all records that will be updated (batch delete by symbol and date)
                print(f"   🗑️  Deleting existing records for update range...")
                for symbol, delta_start_date in forward_updates:
                    delete_sql = """
                        DELETE FROM raw.time_series_daily_adjusted
                        WHERE symbol = %s AND date >= %s
                    """
                    pg_cursor.execute(delete_sql, (symbol, delta_start_date))
                    total_deleted += pg_cursor.rowcount
                
                pg_conn.commit()
                print(f"   ✅ Deleted {total_deleted:,} existing records")
                
                # Process symbols in batches to avoid CASE statement size limits
                print(f"   🔄 Processing {len(forward_updates)} symbols in batches of {symbol_batch_size}...")
                
                for batch_idx in range(0, len(forward_updates), symbol_batch_size):
                    batch_updates = forward_updates[batch_idx:batch_idx + symbol_batch_size]
                    batch_num = (batch_idx // symbol_batch_size) + 1
                    total_batches = (len(forward_updates) + symbol_batch_size - 1) // symbol_batch_size
                    
                    print(f"   📦 Batch {batch_num}/{total_batches}: {len(batch_updates)} symbols")
                    
                    # Build a WHERE clause using IN for symbols and handle dates with CASE
                    symbols_list = ", ".join([f"'{symbol}'" for symbol, _ in batch_updates])
                    
                    # Build CASE statement for delta_start_date per symbol
                    case_conditions = []
                    for symbol, delta_start_date in batch_updates:
                        case_conditions.append(f"WHEN SYMBOL = '{symbol}' THEN '{delta_start_date}'")
                    
                    case_statement = "\n                        ".join(case_conditions)
                    
                    # Fetch all new records in batches
                    select_sql = f"""
                        SELECT {select_columns}
                        FROM RAW.TIME_SERIES_DAILY_ADJUSTED
                        WHERE SYMBOL IN ({symbols_list})
                          AND DATE >= (
                            CASE 
                                {case_statement}
                            END
                          )
                        ORDER BY SYMBOL, DATE
                    """
                    
                    sf_cursor.execute(select_sql)
                    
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
                            rate = total_inserted / elapsed if elapsed > 0 else 0
                            
                            print(f"         Processed {total_inserted:,} records - {rate:.0f} records/sec")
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
    
    def sync_full_updates(self, full_updates, batch_size=100, symbol_batch_size=500):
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
                    INSERT INTO raw.time_series_daily_adjusted ({", ".join(col.lower() for col in columns)})
                    VALUES ({insert_placeholders})
                """
                
                # Process symbols in batches to avoid IN clause size limits
                print(f"   🔄 Processing {len(full_updates)} symbols in batches of {symbol_batch_size}...")
                
                for batch_idx in range(0, len(full_updates), symbol_batch_size):
                    batch_symbols = full_updates[batch_idx:batch_idx + symbol_batch_size]
                    batch_num = (batch_idx // symbol_batch_size) + 1
                    total_batches = (len(full_updates) + symbol_batch_size - 1) // symbol_batch_size
                    
                    print(f"   📦 Batch {batch_num}/{total_batches}: {len(batch_symbols)} symbols")
                    
                    # First, delete all existing records for these symbols (batch delete)
                    symbols_list = ", ".join([f"'{symbol}'" for symbol in batch_symbols])
                    delete_sql = f"DELETE FROM raw.time_series_daily_adjusted WHERE symbol IN ({symbols_list})"
                    pg_cursor.execute(delete_sql)
                    batch_deleted = pg_cursor.rowcount
                    total_deleted += batch_deleted
                    pg_conn.commit()
                    
                    print(f"         Deleted {batch_deleted:,} existing records")
                    
                    # Fetch all records for these symbols in batches
                    select_sql = f"""
                        SELECT {select_columns}
                        FROM RAW.TIME_SERIES_DAILY_ADJUSTED
                        WHERE SYMBOL IN ({symbols_list})
                        ORDER BY SYMBOL, DATE
                    """
                    
                    sf_cursor.execute(select_sql)
                    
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
                            rate = total_inserted / elapsed if elapsed > 0 else 0
                            
                            print(f"         Processed {total_inserted:,} records - {rate:.0f} records/sec")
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
        
        print("🔧 TIME_SERIES_DAILY_ADJUSTED DAILY SYNC")
        print("=" * 50)
        
        start_time = time.time()
        
        # Get watermark symbols
        forward_updates, full_updates = self.get_watermark_symbols()
        
        if forward_updates is None and full_updates is None:
            print(f"   ℹ️  No Time Series Records to Update")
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
        
        print(f"\n✅ TIME_SERIES_DAILY_ADJUSTED DAILY SYNC COMPLETED!")
        print(f"   ⏱️  Total time: {elapsed:.1f} seconds")
        print(f"   📊 Symbols updated: {total_symbols:,}")
        
        return True

def main():
    """Main execution function."""
    syncer = TimeSeriesDailySync()
    success = syncer.sync()
    
    if not success:
        exit(1)

if __name__ == "__main__":
    main()
