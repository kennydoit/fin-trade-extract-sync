#!/usr/bin/env python3
"""
Sync from local fin_trade_craft database to fin_trade_extract_sync
- time_series_daily_adjusted: straightforward copy
- earnings_call_transcripts: generate primary key from content (first 50 + last 50 chars)
"""

import psycopg2
import hashlib
import time

def get_source_connection():
    """Connect to source database (fin_trade_craft)"""
    try:
        conn = psycopg2.connect(
            host="localhost",
            database="fin_trade_craft", 
            user="postgres",
            password="Glaeken01."
        )
        return conn
    except Exception as e:
        print(f"Failed to connect to source database: {e}")
        raise

def get_target_connection():
    """Connect to target database (fin_trade_extract_sync)"""
    try:
        conn = psycopg2.connect(
            host="localhost",
            database="fin_trade_extract_sync", 
            user="postgres",
            password="Glaeken01."
        )
        return conn
    except Exception as e:
        print(f"Failed to connect to target database: {e}")
        raise

class LocalDatabaseSyncer:
    """Sync from local fin_trade_craft to fin_trade_extract_sync"""
    
    def __init__(self):
        self.source_conn = get_source_connection()
        self.target_conn = get_target_connection()
        self.source_cursor = self.source_conn.cursor()
        self.target_cursor = self.target_conn.cursor()
    
    def analyze_source_tables(self):
        """Analyze source tables structure"""
        print("📋 ANALYZING SOURCE TABLES")
        print("=" * 50)
        
        tables = ['time_series_daily_adjusted', 'earnings_call_transcripts']
        
        for table in tables:
            print(f"\n📊 {table}:")
            
            try:
                # Get column info
                self.source_cursor.execute(f"""
                    SELECT column_name, data_type, is_nullable 
                    FROM information_schema.columns 
                    WHERE table_schema = 'source' 
                    AND table_name = '{table}'
                    ORDER BY ordinal_position;
                """)
                
                columns = self.source_cursor.fetchall()
                print(f"   Columns ({len(columns)}):")
                for col_name, data_type, nullable in columns:
                    print(f"      - {col_name}: {data_type} ({'NULL' if nullable == 'YES' else 'NOT NULL'})")
                
                # Get count
                self.source_cursor.execute(f"SELECT COUNT(*) FROM source.{table};")
                count = self.source_cursor.fetchone()[0]
                print(f"   Records: {count:,}")
                
                # Sample data
                if count > 0:
                    self.source_cursor.execute(f"SELECT * FROM source.{table} LIMIT 1;")
                    sample = self.source_cursor.fetchone()
                    print(f"   Sample: {sample[:3] if sample else 'No data'}...")
                
            except Exception as e:
                print(f"   ❌ Error analyzing {table}: {e}")
    def sync_time_series(self):
        """Sync time_series_daily_adjusted with checkpoint recovery"""
        import json
        from pathlib import Path
        print("\n🔄 SYNCING TIME SERIES DATA (with checkpoint)")
        print("-" * 40)
        checkpoint_file = "checkpoint_local_timeseries.json"
        try:
            # Get source count
            self.source_cursor.execute("SELECT COUNT(*) FROM source.time_series_daily_adjusted;")
            source_count = self.source_cursor.fetchone()[0]
            print(f"📊 Source records: {source_count:,}")
            if source_count == 0:
                print("⚠️  No data to sync")
                return
            # Get source table structure
            self.source_cursor.execute("""
                SELECT column_name, data_type, character_maximum_length, is_nullable
                FROM information_schema.columns 
                WHERE table_schema = 'source' 
                AND table_name = 'time_series_daily_adjusted'
                ORDER BY ordinal_position;
            """)
            source_columns = self.source_cursor.fetchall()
            column_names = [col[0] for col in source_columns]
            placeholders = ', '.join(['%s'] * len(column_names))
            insert_sql = f"""
            INSERT INTO raw.time_series_daily_adjusted ({', '.join(f'"{col}"' for col in column_names)})
            VALUES ({placeholders})
            """
            # Check for checkpoint
            processed = 0
            if Path(checkpoint_file).exists():
                with open(checkpoint_file, "r") as f:
                    checkpoint = json.load(f)
                    processed = checkpoint.get("processed", 0)
                print(f"🔄 Resuming from checkpoint: {processed:,} records processed")
            else:
                # Drop and recreate for clean sync
                self.target_cursor.execute("DROP TABLE IF EXISTS raw.time_series_daily_adjusted CASCADE;")
                col_definitions = []
                for col_name, data_type, max_length, nullable in source_columns:
                    if data_type == 'character varying':
                        pg_type = f"VARCHAR({max_length})" if max_length else "TEXT"
                    elif data_type in ['numeric', 'decimal']:
                        pg_type = "NUMERIC"
                    elif data_type == 'bigint':
                        pg_type = "BIGINT"
                    elif data_type == 'integer':
                        pg_type = "INTEGER"
                    elif data_type == 'date':
                        pg_type = "DATE"
                    elif data_type.startswith('timestamp'):
                        pg_type = "TIMESTAMP"
                    else:
                        pg_type = "TEXT"
                    null_constraint = "" if nullable == 'YES' else ""
                    col_definitions.append(f'"{col_name}" {pg_type}{null_constraint}')
                create_sql = f"""
                CREATE TABLE raw.time_series_daily_adjusted (
                    {','.join(col_definitions)}
                );
                """
                self.target_cursor.execute(create_sql)
                self.target_conn.commit()
            # Create performance indexes
            print("📊 Creating indexes...")
            indexes = [
                "CREATE INDEX idx_ts_symbol_date ON raw.time_series_daily_adjusted (symbol, date);",
                "CREATE INDEX idx_ts_date ON raw.time_series_daily_adjusted (date);",
                "CREATE INDEX idx_ts_symbol ON raw.time_series_daily_adjusted (symbol);"
            ]
            for idx_sql in indexes:
                try:
                    self.target_cursor.execute(idx_sql)
                    self.target_conn.commit()
                except Exception as e:
                    print(f"   ⚠️  Index creation failed: {e}")
            batch_size = 10000
            start_time = time.time()
            while processed < source_count:
                self.source_cursor.execute(f"""
                    SELECT * FROM source.time_series_daily_adjusted 
                    ORDER BY symbol, date
                    LIMIT {batch_size} OFFSET {processed}
                """)
                batch = self.source_cursor.fetchall()
                if not batch:
                    break
                self.target_cursor.executemany(insert_sql, batch)
                self.target_conn.commit()
                processed += len(batch)
                # Save checkpoint every batch
                with open(checkpoint_file, "w") as f:
                    json.dump({"processed": processed}, f)
                elapsed = time.time() - start_time
                records_per_sec = processed / elapsed if elapsed > 0 else 0
                progress = (processed / source_count) * 100
                print(f"   ✅ {processed:,}/{source_count:,} ({progress:.1f}%) | {records_per_sec:.0f} rec/sec")
            # Verify
            self.target_cursor.execute("SELECT COUNT(*) FROM raw.time_series_daily_adjusted;")
            target_count = self.target_cursor.fetchone()[0]
            print(f"🎉 Time series sync complete!")
            print(f"   Source: {source_count:,}")
            print(f"   Target: {target_count:,}")
            print(f"   Success: {(target_count/source_count)*100:.1f}%")
            # Remove checkpoint file on success
            if target_count == source_count and Path(checkpoint_file).exists():
                Path(checkpoint_file).unlink()
        except Exception as e:
            print(f"❌ Time series sync failed: {e}")
            self.target_conn.rollback()
    
    def generate_content_key(self, content):
        """Generate primary key from content (first 50 + last 50 characters)"""
        if not content or len(content) == 0:
            return "empty_content"
        
        content_str = str(content)
        
        if len(content_str) <= 100:
            # If content is short, use the whole thing
            key_content = content_str
        else:
            # First 50 + last 50 characters
            key_content = content_str[:50] + content_str[-50:]
        
        # Create a hash for consistency and to handle special characters
        return hashlib.md5(key_content.encode('utf-8')).hexdigest()
    
    def sync_earnings_transcripts(self):
        """Sync earnings_call_transcripts with generated primary keys"""
        print("\n🔄 SYNCING EARNINGS TRANSCRIPTS")
        print("-" * 40)
        
        try:
            # Get source count  
            self.source_cursor.execute("SELECT COUNT(*) FROM source.earnings_call_transcripts;")
            source_count = self.source_cursor.fetchone()[0]
            print(f"📊 Source records: {source_count:,}")
            
            if source_count == 0:
                print("⚠️  No data to sync")
                return
            
            # Create target table
            print("🔧 Creating target table with primary key...")
            
            self.target_cursor.execute("DROP TABLE IF EXISTS raw.earnings_call_transcript CASCADE;")
            
            # Get source structure
            self.source_cursor.execute("""
                SELECT column_name, data_type, character_maximum_length, is_nullable
                FROM information_schema.columns 
                WHERE table_schema = 'source' 
                AND table_name = 'earnings_call_transcripts'
                ORDER BY ordinal_position;
            """)
            
            source_columns = self.source_cursor.fetchall()
            
            # Build target table with additional primary key
            col_definitions = ['content_key VARCHAR(32) PRIMARY KEY']  # MD5 hash key
            
            for col_name, data_type, max_length, nullable in source_columns:
                if data_type == 'character varying':
                    pg_type = f"VARCHAR({max_length})" if max_length else "TEXT"
                elif data_type in ['numeric', 'decimal']:
                    pg_type = "NUMERIC"
                elif data_type == 'text':
                    pg_type = "TEXT"
                elif data_type == 'date':
                    pg_type = "DATE"
                elif data_type.startswith('timestamp'):
                    pg_type = "TIMESTAMP"
                else:
                    pg_type = "TEXT"
                
                col_definitions.append(f'"{col_name}" {pg_type}')
            
            create_sql = f"""
            CREATE TABLE raw.earnings_call_transcript (
                {','.join(col_definitions)}
            );
            """
            
            self.target_cursor.execute(create_sql)
            self.target_conn.commit()
            
            # Copy data with generated keys
            print("🚀 Copying data with generated primary keys...")
            
            batch_size = 1000  # Smaller batches due to text processing
            processed = 0
            start_time = time.time()
            
            # Get column names
            source_col_names = [col[0] for col in source_columns]
            target_col_names = ['content_key'] + source_col_names
            
            # Find content column index
            content_col_idx = None
            for i, col_name in enumerate(source_col_names):
                if 'content' in col_name.lower():
                    content_col_idx = i
                    print(f"   📝 Found content column: {col_name} (index {i})")
                    break
            
            if content_col_idx is None:
                print("❌ Could not find content column!")
                return
            
            placeholders = ', '.join(['%s'] * len(target_col_names))
            insert_sql = f"""
            INSERT INTO raw.earnings_call_transcript ({', '.join(f'"{col}"' for col in target_col_names)})
            VALUES ({placeholders})
            ON CONFLICT (content_key) DO NOTHING
            """
            
            while processed < source_count:
                # Fetch batch
                self.source_cursor.execute(f"""
                    SELECT * FROM source.earnings_call_transcripts 
                    LIMIT {batch_size} OFFSET {processed}
                """)
                
                batch = self.source_cursor.fetchall()
                if not batch:
                    break
                
                # Process batch with generated keys
                processed_batch = []
                for row in batch:
                    content = row[content_col_idx] if content_col_idx < len(row) else ""
                    content_key = self.generate_content_key(content)
                    
                    # Add content_key as first column
                    new_row = (content_key,) + row
                    processed_batch.append(new_row)
                
                # Insert batch
                try:
                    self.target_cursor.executemany(insert_sql, processed_batch)
                    self.target_conn.commit()
                    
                    processed += len(batch)
                    elapsed = time.time() - start_time
                    records_per_sec = processed / elapsed if elapsed > 0 else 0
                    progress = (processed / source_count) * 100
                    
                    print(f"   ✅ {processed:,}/{source_count:,} ({progress:.1f}%) | {records_per_sec:.0f} rec/sec")
                    
                except Exception as e:
                    print(f"   ❌ Batch failed: {e}")
                    self.target_conn.rollback()
            
            # Verify
            self.target_cursor.execute("SELECT COUNT(*) FROM raw.earnings_call_transcript;")
            target_count = self.target_cursor.fetchone()[0]
            
            # Check for duplicates by content key
            self.target_cursor.execute("SELECT COUNT(DISTINCT content_key) FROM raw.earnings_call_transcript;")
            unique_keys = self.target_cursor.fetchone()[0]
            
            print(f"🎉 Earnings transcripts sync complete!")
            print(f"   Source: {source_count:,}")
            print(f"   Target: {target_count:,}")
            print(f"   Unique keys: {unique_keys:,}")
            print(f"   Success: {(target_count/source_count)*100:.1f}%")
            
            if unique_keys < target_count:
                print(f"   ⚠️  {target_count - unique_keys} duplicate content keys detected")
            
        except Exception as e:
            print(f"❌ Earnings transcripts sync failed: {e}")
            self.target_conn.rollback()
    
    def __del__(self):
        """Cleanup connections"""
        try:
            if hasattr(self, 'source_conn'):
                self.source_conn.close()
            if hasattr(self, 'target_conn'):
                self.target_conn.close()
        except:
            pass

def main():
    print("🔄 LOCAL DATABASE SYNC")
    print("=" * 60)
    print("Source: fin_trade_craft.source")
    print("Target: fin_trade_extract_sync.raw")
    print("=" * 60)
    
    try:
        syncer = LocalDatabaseSyncer()
        
        # Analyze source tables
        syncer.analyze_source_tables()
        
        # Confirm before proceeding
        response = input("\nProceed with sync? (y/n): ").lower()
        if response != 'y':
            print("Sync cancelled.")
            return
        
        # Sync time series (straightforward)
        syncer.sync_time_series()
        
        # Sync earnings transcripts (with key generation)
        syncer.sync_earnings_transcripts()
        
        print(f"\n🎉 LOCAL DATABASE SYNC COMPLETED!")
        print("Both tables synchronized with optimized schemas and indexes.")
        
    except Exception as e:
        print(f"❌ Sync failed: {e}")

if __name__ == "__main__":
    main()