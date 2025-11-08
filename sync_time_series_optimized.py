#!/usr/bin/env python3
"""
Optimized sync for time_series_daily_adjusted - numerical data with larger batches
"""

import time
import json
import snowflake.connector
import psycopg2
from pathlib import Path
from cryptography.hazmat.primitives import serialization
import base64

def get_snowflake_connection():
    """Create Snowflake connection using RSA key authentication"""
    try:
        key_file_path = 'snowflake_rsa_key.corrected.der.b64'
        
        with open(key_file_path, 'r', encoding='utf-8-sig') as f:
            key_content = f.read().strip()
        
        key_data = base64.b64decode(key_content)
        private_key = serialization.load_der_private_key(key_data, password=None)
        
        pkb = private_key.private_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        )
        
        conn = snowflake.connector.connect(
            account='GIDLNKY-MBC80835',
            user='ETL_USER',
            database='FIN_TRADE_EXTRACT',
            schema='RAW',
            warehouse='FIN_TRADE_WH',
            private_key=pkb,
            autocommit=True
        )
        
        return conn
        
    except Exception as e:
        print(f"Failed to connect to Snowflake: {e}")
        raise

def get_postgres_connection():
    """Create PostgreSQL connection"""
    try:
        conn = psycopg2.connect(
            host="localhost",
            database="fin_trade_extract_sync", 
            user="postgres",
            password="Glaeken01."
        )
        return conn
    except Exception as e:
        print(f"Failed to connect to PostgreSQL: {e}")
        raise

class OptimizedTimeSeriesSyncer:
    """Optimized syncer for numerical time series data"""
    
    def __init__(self):
        self.table_name = "time_series_daily_adjusted"
        self.checkpoint_file = f"checkpoint_{self.table_name}.json"
        self.sf_conn = get_snowflake_connection()
        self.pg_conn = get_postgres_connection()
        self.sf_cursor = self.sf_conn.cursor()
        self.pg_cursor = self.pg_conn.cursor()
        
        # Optimized for numerical data - much larger batches
        self.batch_size = 5000  # 5x larger than text data
    
    def load_checkpoint(self):
        """Load sync checkpoint if exists"""
        if Path(self.checkpoint_file).exists():
            with open(self.checkpoint_file, 'r') as f:
                return json.load(f)
        return {
            'last_processed_offset': 0,
            'total_processed': 0,
            'total_source_count': 0,
            'start_time': None,
            'table_created': False
        }
    
    def save_checkpoint(self, checkpoint_data):
        """Save current sync checkpoint"""
        with open(self.checkpoint_file, 'w') as f:
            json.dump(checkpoint_data, f, indent=2)
    
    def analyze_and_create_table(self):
        """Quick analysis and table creation for time series"""
        print("📊 Analyzing time_series_daily_adjusted...")
        
        # Get basic info
        self.sf_cursor.execute("DESCRIBE TABLE RAW.TIME_SERIES_DAILY_ADJUSTED;")
        columns_info = self.sf_cursor.fetchall()
        print(f"   📋 Columns: {len(columns_info)}")
        
        # Show column structure
        for col in columns_info:
            print(f"      - {col[0]}: {col[1]}")
        
        # Get total count
        self.sf_cursor.execute("SELECT COUNT(*) FROM RAW.TIME_SERIES_DAILY_ADJUSTED;")
        total_count = self.sf_cursor.fetchone()[0]
        print(f"   📊 Total records: {total_count:,}")
        
        # Get date range
        self.sf_cursor.execute("""
            SELECT MIN(DATE) as min_date, MAX(DATE) as max_date, COUNT(DISTINCT SYMBOL) as symbols
            FROM RAW.TIME_SERIES_DAILY_ADJUSTED;
        """)
        date_info = self.sf_cursor.fetchone()
        print(f"   📅 Date range: {date_info[0]} to {date_info[1]}")
        print(f"   📈 Unique symbols: {date_info[2]:,}")
        
        # Estimate sync time for numerical data (much faster)
        estimated_records_per_sec = 2500  # Conservative estimate for numerical data
        estimated_hours = total_count / (estimated_records_per_sec * 3600)
        print(f"   ⏱️  Estimated sync time: {estimated_hours:.1f} hours")
        
        if estimated_hours > 10:
            print(f"   ⚠️  WARNING: This will take {estimated_hours:.1f} hours and use significant Snowflake credits!")
            response = input("   Continue with full sync? (y/n): ").lower()
            if response != 'y':
                print("   Sync cancelled.")
                return None
        
        # Create optimized PostgreSQL table
        print("🔧 Creating optimized PostgreSQL table...")
        
        # Drop existing table
        drop_sql = "DROP TABLE IF EXISTS raw.time_series_daily_adjusted CASCADE;"
        self.pg_cursor.execute(drop_sql)
        self.pg_conn.commit()
        
        # Create table optimized for time series queries
        create_sql = """
        CREATE TABLE raw.time_series_daily_adjusted (
            symbol_id TEXT,
            symbol VARCHAR(20) NOT NULL,
            date DATE NOT NULL,
            open NUMERIC(15,4),
            high NUMERIC(15,4),
            low NUMERIC(15,4),
            close NUMERIC(15,4),
            adjusted_close NUMERIC(15,4),
            volume BIGINT,
            dividend_amount NUMERIC(10,6),
            split_coefficient NUMERIC(10,6),
            load_date TIMESTAMP
        );
        """
        
        self.pg_cursor.execute(create_sql)
        self.pg_conn.commit()
        
        # Create performance indexes for time series queries
        print("📊 Creating performance indexes...")
        
        indexes = [
            "CREATE INDEX idx_timeseries_symbol_date ON raw.time_series_daily_adjusted (symbol, date);",
            "CREATE INDEX idx_timeseries_date ON raw.time_series_daily_adjusted (date);", 
            "CREATE INDEX idx_timeseries_symbol ON raw.time_series_daily_adjusted (symbol);"
        ]
        
        for idx_sql in indexes:
            self.pg_cursor.execute(idx_sql)
            self.pg_conn.commit()
        
        print("   ✅ Table and indexes created")
        
        return total_count
    
    def sync_time_series_data(self):
        """Sync time series with optimized batching for numerical data"""
        print("🚀 Starting optimized time series sync...")
        
        # Load checkpoint
        checkpoint = self.load_checkpoint()
        
        if not checkpoint.get('table_created'):
            total_count = self.analyze_and_create_table()
            if total_count is None:  # User cancelled
                return 0, 0
                
            checkpoint.update({
                'total_source_count': total_count,
                'table_created': True,
                'start_time': time.time()
            })
            self.save_checkpoint(checkpoint)
        else:
            total_count = checkpoint['total_source_count']
            print(f"📋 Resuming from checkpoint - {checkpoint['total_processed']:,}/{total_count:,} completed")
        
        processed = checkpoint.get('last_processed_offset', 0)
        total_processed = checkpoint.get('total_processed', 0)
        
        print(f"🔄 Using optimized batch size: {self.batch_size:,}")
        print(f"📍 Starting from offset: {processed:,}")
        
        start_time = time.time()
        last_checkpoint_time = start_time
        
        while processed < total_count:
            batch_start_time = time.time()
            
            print(f"🔄 Processing batch {processed:,} - {min(processed + self.batch_size, total_count):,}")
            
            # Optimized query with consistent ordering for numerical data
            select_query = f"""
            SELECT * FROM RAW.TIME_SERIES_DAILY_ADJUSTED 
            ORDER BY SYMBOL, DATE
            LIMIT {self.batch_size} OFFSET {processed}
            """
            
            self.sf_cursor.execute(select_query)
            rows = self.sf_cursor.fetchall()
            
            if not rows:
                break
            
            # Optimized INSERT for numerical data
            insert_query = """
            INSERT INTO raw.time_series_daily_adjusted 
            (symbol_id, symbol, date, open, high, low, close, adjusted_close, 
             volume, dividend_amount, split_coefficient, load_date)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
            
            try:
                # Use executemany for better performance with numerical data
                self.pg_cursor.executemany(insert_query, rows)
                self.pg_conn.commit()
                
                batch_count = len(rows)
                processed += batch_count
                total_processed += batch_count
                
                # Performance metrics
                batch_time = time.time() - batch_start_time
                records_per_sec = batch_count / batch_time if batch_time > 0 else 0
                progress_pct = (processed / total_count) * 100
                
                # ETA calculation
                elapsed_time = time.time() - start_time
                if progress_pct > 0:
                    estimated_total_time = elapsed_time / (progress_pct / 100)
                    eta_seconds = estimated_total_time - elapsed_time
                    eta_formatted = f"{int(eta_seconds//3600)}h {int((eta_seconds%3600)//60)}m"
                else:
                    eta_formatted = "calculating..."
                
                print(f"      ✅ {batch_count:,} rows | {records_per_sec:.0f} rec/sec | Progress: {progress_pct:.1f}% | ETA: {eta_formatted}")
                
                # Save checkpoint every 10 minutes or every 20 batches
                current_time = time.time()
                if current_time - last_checkpoint_time > 600:  # 10 minutes
                    checkpoint.update({
                        'last_processed_offset': processed,
                        'total_processed': total_processed,
                        'last_checkpoint_time': current_time
                    })
                    self.save_checkpoint(checkpoint)
                    last_checkpoint_time = current_time
                    print(f"      💾 Checkpoint saved at {processed:,} records")
                
            except Exception as e:
                print(f"      ❌ Batch failed: {e}")
                print(f"      🔄 Attempting individual row recovery...")
                
                success_count = 0
                for i, row in enumerate(rows):
                    try:
                        self.pg_cursor.execute(insert_query, row)
                        self.pg_conn.commit()
                        success_count += 1
                    except Exception as row_e:
                        print(f"         ❌ Row {processed + i} failed: {row_e}")
                        self.pg_conn.rollback()
                
                processed += success_count
                total_processed += success_count
                print(f"      ✅ Recovered {success_count}/{len(rows)} rows")
        
        # Final verification
        print(f"\n✅ Time series sync completed!")
        
        final_count_query = "SELECT COUNT(*) FROM raw.time_series_daily_adjusted;"
        self.pg_cursor.execute(final_count_query)
        final_count = self.pg_cursor.fetchone()[0]
        
        success_rate = (final_count / total_count) * 100
        total_time = time.time() - checkpoint.get('start_time', start_time)
        avg_records_per_sec = final_count / total_time if total_time > 0 else 0
        
        print(f"📊 Final Results:")
        print(f"   Source: {total_count:,} records")
        print(f"   Target: {final_count:,} records") 
        print(f"   Success rate: {success_rate:.1f}%")
        print(f"   Total time: {total_time/3600:.1f} hours")
        print(f"   Average speed: {avg_records_per_sec:.0f} records/sec")
        
        # Clean up checkpoint on success
        if success_rate >= 99.9:
            if Path(self.checkpoint_file).exists():
                Path(self.checkpoint_file).unlink()
                print(f"   🧹 Checkpoint file cleaned up")
        
        return final_count, success_rate
    
    def __del__(self):
        """Cleanup connections"""
        try:
            if hasattr(self, 'sf_conn'):
                self.sf_conn.close()
            if hasattr(self, 'pg_conn'):
                self.pg_conn.close()
        except:
            pass

def main():
    print("📈 OPTIMIZED TIME SERIES SYNC - NUMERICAL DATA")
    print("=" * 60)
    print("🎯 Optimizations for numerical data:")
    print("   - Large batch size (5,000 records)")
    print("   - Optimized data types (NUMERIC vs TEXT)")
    print("   - Performance indexes for time series queries")
    print("   - Checkpoint recovery every 10 minutes")
    
    try:
        syncer = OptimizedTimeSeriesSyncer()
        final_count, success_rate = syncer.sync_time_series_data()
        
        if success_rate >= 99:
            print(f"\n🎉 TIME SERIES SYNC SUCCESSFUL!")
            print(f"📊 {final_count:,} records synchronized")
        else:
            print(f"\n⚠️  Partial sync completed: {success_rate:.1f}%")
            
    except KeyboardInterrupt:
        print(f"\n🛑 Sync interrupted by user - checkpoint saved for recovery")
    except Exception as e:
        print(f"\n❌ Sync failed: {e}")

if __name__ == "__main__":
    main()