#!/usr/bin/env python3
"""
Specialized sync strategy for large tables (earnings_call_transcript and time_series_daily_adjusted)
These tables have massive datasets requiring careful memory management and checkpoint recovery.
"""

import time
import json
import snowflake.connector
import psycopg2
import os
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

class LargeTableSyncer:
    """Specialized syncer for large tables with checkpoint recovery"""
    
    def __init__(self, table_name):
        self.table_name = table_name
        self.checkpoint_file = f"checkpoint_{table_name}.json"
        self.sf_conn = get_snowflake_connection()
        self.pg_conn = get_postgres_connection()
        self.sf_cursor = self.sf_conn.cursor()
        self.pg_cursor = self.pg_conn.cursor()
        
        # Optimized batch sizes for large datasets
        self.batch_sizes = {
            'earnings_call_transcript': 100,    # Smaller due to large TEXT columns
            'time_series_daily_adjusted': 2000  # Larger as numeric data is compact
        }
    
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
    
    def analyze_table_structure(self):
        """Analyze source table structure and create optimized PostgreSQL table"""
        print(f"📋 Analyzing {self.table_name} structure...")
        
        # Get column information
        describe_query = f"DESCRIBE TABLE RAW.{self.table_name.upper()};"
        self.sf_cursor.execute(describe_query)
        columns_info = self.sf_cursor.fetchall()
        
        print(f"   📊 Found {len(columns_info)} columns")
        
        # Show sample of columns
        for i, col in enumerate(columns_info[:5]):
            print(f"      - {col[0]}: {col[1]} ({'NOT NULL' if col[3] == 'N' else 'NULLABLE'})")
        if len(columns_info) > 5:
            print(f"      ... and {len(columns_info) - 5} more columns")
        
        # Get total count
        count_query = f"SELECT COUNT(*) FROM RAW.{self.table_name.upper()};"
        self.sf_cursor.execute(count_query)
        total_count = self.sf_cursor.fetchone()[0]
        
        # Estimate memory requirements
        avg_row_query = f"""
        SELECT 
            AVG(LENGTH(OBJECT_CONSTRUCT(*))) as avg_row_size_bytes
        FROM RAW.{self.table_name.upper()}
        LIMIT 1000;
        """
        
        try:
            self.sf_cursor.execute(avg_row_query)
            avg_row_size = self.sf_cursor.fetchone()[0] or 1000  # Default if query fails
        except:
            avg_row_size = 1000  # Conservative estimate
        
        estimated_size_gb = (total_count * avg_row_size) / (1024**3)
        
        print(f"   📊 Total records: {total_count:,}")
        print(f"   📏 Estimated size: {estimated_size_gb:.2f} GB")
        print(f"   🧮 Avg row size: {avg_row_size:.0f} bytes")
        
        return columns_info, total_count, estimated_size_gb
    
    def create_optimized_postgres_table(self, columns_info):
        """Create PostgreSQL table optimized for large dataset"""
        print(f"🔧 Creating optimized PostgreSQL table for {self.table_name}...")
        
        # Drop existing table
        drop_query = f"DROP TABLE IF EXISTS raw.{self.table_name} CASCADE;"
        self.pg_cursor.execute(drop_query)
        self.pg_conn.commit()
        
        # Generate column definitions
        create_columns = []
        for col in columns_info:
            col_name = col[0].lower()
            col_type = col[1].upper()
            
            # Optimized type mapping for large tables
            if 'VARCHAR' in col_type:
                if '(' in col_type:
                    size = int(col_type.split('(')[1].split(')')[0])
                    if size > 10485760 or size > 65535:  # Use TEXT for very large varchar
                        pg_type = 'TEXT'
                    else:
                        pg_type = f'VARCHAR({min(size, 10485760)})'
                else:
                    pg_type = 'TEXT'
            elif col_type in ['NUMBER', 'FLOAT', 'DOUBLE']:
                pg_type = 'NUMERIC'
            elif col_type == 'DATE':
                pg_type = 'DATE'
            elif col_type.startswith('TIMESTAMP'):
                pg_type = 'TIMESTAMP'
            elif col_type == 'BOOLEAN':
                pg_type = 'BOOLEAN'
            else:
                pg_type = 'TEXT'
            
            create_columns.append(f'"{col_name}" {pg_type}')
        
        # Create table with performance optimizations
        create_table_sql = f"""
        CREATE TABLE raw.{self.table_name} (
            {','.join(create_columns)}
        );
        """
        
        self.pg_cursor.execute(create_table_sql)
        self.pg_conn.commit()
        
        # Create indexes for common query patterns if this is time series data
        if 'time_series' in self.table_name.lower():
            try:
                # Index on symbol and date for time series queries
                index_sql = f"CREATE INDEX IF NOT EXISTS idx_{self.table_name}_symbol_date ON raw.{self.table_name} (symbol, date);"
                self.pg_cursor.execute(index_sql)
                self.pg_conn.commit()
                print(f"   📊 Created performance index on symbol, date")
            except Exception as e:
                print(f"   ⚠️  Could not create index: {e}")
        
        print(f"   ✅ Table created with {len(create_columns)} nullable columns")
    
    def sync_with_checkpoint_recovery(self):
        """Sync large table with checkpoint recovery and progress tracking"""
        print(f"🚀 Starting large table sync for {self.table_name}")
        
        # Load checkpoint
        checkpoint = self.load_checkpoint()
        
        # Analyze if not done before
        if not checkpoint.get('table_created'):
            columns_info, total_count, estimated_size = self.analyze_table_structure()
            self.create_optimized_postgres_table(columns_info)
            
            checkpoint.update({
                'total_source_count': total_count,
                'table_created': True,
                'start_time': time.time(),
                'estimated_size_gb': estimated_size
            })
            self.save_checkpoint(checkpoint)
        else:
            total_count = checkpoint['total_source_count']
            print(f"📋 Resuming from checkpoint - {checkpoint['total_processed']:,}/{total_count:,} completed")
        
        # Get optimized batch size
        batch_size = self.batch_sizes.get(self.table_name, 1000)
        processed = checkpoint.get('last_processed_offset', 0)
        total_processed = checkpoint.get('total_processed', 0)
        
        print(f"🔄 Using batch size: {batch_size}")
        print(f"📍 Starting from offset: {processed:,}")
        
        # Track performance
        start_time = time.time()
        last_checkpoint_time = start_time
        
        while processed < total_count:
            batch_start_time = time.time()
            
            print(f"🔄 Processing batch {processed:,} - {min(processed + batch_size, total_count):,}")
            
            # Get primary key or ordering column for consistent pagination
            order_column = self.get_ordering_column()
            
            # Fetch batch from Snowflake
            select_query = f"""
            SELECT * FROM RAW.{self.table_name.upper()} 
            ORDER BY {order_column}
            LIMIT {batch_size} OFFSET {processed}
            """
            
            self.sf_cursor.execute(select_query)
            rows = self.sf_cursor.fetchall()
            
            if not rows:
                break
            
            # Get column names for INSERT
            describe_query = f"DESCRIBE TABLE RAW.{self.table_name.upper()};"
            self.sf_cursor.execute(describe_query)
            columns_info = self.sf_cursor.fetchall()
            column_names = [col[0].lower() for col in columns_info]
            
            # Build parameterized INSERT
            placeholders = ', '.join(['%s'] * len(column_names))
            insert_query = f"""
            INSERT INTO raw.{self.table_name} ({', '.join(f'"{col}"' for col in column_names)})
            VALUES ({placeholders})
            """
            
            # Execute batch with error handling
            try:
                self.pg_cursor.executemany(insert_query, rows)
                self.pg_conn.commit()
                
                batch_count = len(rows)
                processed += batch_count
                total_processed += batch_count
                
                # Calculate performance metrics
                batch_time = time.time() - batch_start_time
                records_per_sec = batch_count / batch_time if batch_time > 0 else 0
                progress_pct = (processed / total_count) * 100
                
                # Time estimates
                elapsed_time = time.time() - start_time
                if progress_pct > 0:
                    estimated_total_time = elapsed_time / (progress_pct / 100)
                    eta_seconds = estimated_total_time - elapsed_time
                    eta_formatted = f"{int(eta_seconds//3600)}h {int((eta_seconds%3600)//60)}m"
                else:
                    eta_formatted = "calculating..."
                
                print(f"      ✅ {batch_count} rows | {records_per_sec:.0f} rec/sec | Progress: {progress_pct:.1f}% | ETA: {eta_formatted}")
                
                # Save checkpoint every 5 minutes or every 10 batches (whichever is less frequent)
                current_time = time.time()
                if current_time - last_checkpoint_time > 300:  # 5 minutes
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
                
                # Try individual row inserts for this batch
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
        
        # Final verification and cleanup
        print(f"\n✅ Sync completed for {self.table_name}")
        
        # Verify final count
        final_count_query = f"SELECT COUNT(*) FROM raw.{self.table_name};"
        self.pg_cursor.execute(final_count_query)
        final_count = self.pg_cursor.fetchone()[0]
        
        success_rate = (final_count / total_count) * 100
        total_time = time.time() - checkpoint.get('start_time', start_time)
        avg_records_per_sec = final_count / total_time if total_time > 0 else 0
        
        print(f"📊 Final verification:")
        print(f"   Source: {total_count:,} records")
        print(f"   Target: {final_count:,} records") 
        print(f"   Success rate: {success_rate:.1f}%")
        print(f"   Total time: {total_time/3600:.1f} hours")
        print(f"   Avg speed: {avg_records_per_sec:.0f} records/sec")
        
        # Clean up checkpoint file on success
        if success_rate >= 99.9:
            if Path(self.checkpoint_file).exists():
                Path(self.checkpoint_file).unlink()
                print(f"   🧹 Checkpoint file cleaned up")
        
        return final_count, success_rate
    
    def get_ordering_column(self):
        """Get appropriate column for consistent ordering"""
        # Common patterns for ordering in financial data
        common_order_columns = [
            'date', 'timestamp', 'created_at', 'updated_at', 
            'symbol', 'id', 'primary_key'
        ]
        
        # Get column names
        describe_query = f"DESCRIBE TABLE RAW.{self.table_name.upper()};"
        self.sf_cursor.execute(describe_query)
        columns_info = self.sf_cursor.fetchall()
        column_names = [col[0].lower() for col in columns_info]
        
        # Find best ordering column
        for order_col in common_order_columns:
            if order_col in column_names:
                return order_col.upper()
        
        # Default to first column if no common pattern found
        return columns_info[0][0] if columns_info else 'ROWID'
    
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
    print("🚀 LARGE TABLE SYNCHRONIZATION STRATEGY")
    print("=" * 60)
    
    large_tables = [
        'earnings_call_transcript',  # ~6.3M records, 4.7GB
        'time_series_daily_adjusted'  # ~42M records, 47GB  
    ]
    
    results = {}
    
    for table_name in large_tables:
        print(f"\n🎯 Processing {table_name}...")
        print("-" * 50)
        
        try:
            syncer = LargeTableSyncer(table_name)
            final_count, success_rate = syncer.sync_with_checkpoint_recovery()
            
            results[table_name] = {
                'final_count': final_count,
                'success_rate': success_rate,
                'status': 'completed' if success_rate >= 99.9 else 'partial'
            }
            
            print(f"✅ {table_name} sync completed with {success_rate:.1f}% success rate")
            
        except Exception as e:
            print(f"❌ {table_name} sync failed: {e}")
            results[table_name] = {
                'final_count': 0,
                'success_rate': 0,
                'status': 'failed',
                'error': str(e)
            }
    
    # Summary
    print(f"\n📋 LARGE TABLES SYNC SUMMARY")
    print("=" * 60)
    
    total_records = 0
    successful_tables = 0
    
    for table, result in results.items():
        status_emoji = "✅" if result['status'] == 'completed' else "⚠️" if result['status'] == 'partial' else "❌"
        print(f"{status_emoji} {table:<25} | {result['final_count']:>12,} records | {result['success_rate']:>6.1f}%")
        
        if result['status'] == 'completed':
            successful_tables += 1
        total_records += result['final_count']
    
    print("-" * 60)
    print(f"📊 Total records synced: {total_records:,}")
    print(f"✅ Successful tables: {successful_tables}/{len(large_tables)}")
    
    if successful_tables == len(large_tables):
        print("🎉 ALL LARGE TABLES SUCCESSFULLY SYNCHRONIZED!")
    else:
        print("⚠️  Some tables need attention - check individual results")

if __name__ == "__main__":
    main()