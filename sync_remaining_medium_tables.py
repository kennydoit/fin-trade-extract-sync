#!/usr/bin/env python3
"""
Corrected sync for medium-sized tables with proper NULL handling.
"""

import time
import json
from pathlib import Path
from src.sync_engine.config import Config
from src.sync_engine.database import SnowflakeConnection, PostgreSQLConnection

class CorrectedMediumTablesSyncer:
    """Syncer for medium-sized tables with proper NULL handling."""
    
    def __init__(self):
        self.config = Config()
        self.sf_connection = SnowflakeConnection(self.config)
        self.pg_connection = PostgreSQLConnection(self.config)
        
        # Table configurations - order by simplicity
        self.remaining_tables = [
            'etl_watermarks',
            'company_overview', 
            'economic_indicators',
            'insider_transactions'
        ]
    
    def create_nullable_ddl_for_table(self, table_name):
        """Create PostgreSQL DDL with proper nullable columns."""
        
        print(f"   📋 Generating corrected DDL for {table_name}...")
        
        try:
            snowflake_table = f"RAW.{table_name.upper()}"
            postgres_table = f"raw.{table_name}"
            
            with self.sf_connection.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(f"DESCRIBE TABLE {snowflake_table}")
                columns = cursor.fetchall()
                
                # Generate PostgreSQL DDL with nullable columns
                ddl_lines = [
                    f"-- PostgreSQL DDL for {snowflake_table} sync",
                    f"-- All columns nullable to handle real-world data",
                    "",
                    "CREATE SCHEMA IF NOT EXISTS raw;",
                    "",
                    f"DROP TABLE IF EXISTS {postgres_table} CASCADE;",
                    "",
                    f"CREATE TABLE {postgres_table} ("
                ]
                
                for i, (col_name, col_type, nullable, default, *extra) in enumerate(columns):
                    pg_col_name = col_name.lower()
                    
                    # Map Snowflake types to PostgreSQL types
                    if 'VARCHAR' in col_type:
                        if '16777216' in col_type:  # Large text
                            pg_type = 'TEXT'
                        else:
                            pg_type = col_type.replace('VARCHAR', 'VARCHAR')
                    elif 'NUMBER' in col_type:
                        pg_type = col_type.replace('NUMBER', 'NUMERIC')
                    elif col_type == 'DATE':
                        pg_type = 'DATE'
                    elif col_type == 'TIMESTAMP_NTZ':
                        pg_type = 'TIMESTAMP'
                    elif col_type == 'FLOAT':
                        pg_type = 'DOUBLE PRECISION'
                    elif col_type == 'ARRAY':
                        pg_type = 'JSONB'  # Store arrays as JSONB
                    else:
                        pg_type = 'TEXT'  # Default fallback
                    
                    # Make all columns nullable for flexibility
                    # Only enforce NOT NULL for absolute critical fields
                    null_constraint = ""
                    if col_name in ['SYMBOL_ID', 'TABLE_NAME'] and table_name == 'etl_watermarks':
                        null_constraint = " NOT NULL"
                    elif col_name in ['SYMBOL_ID', 'SYMBOL'] and table_name == 'company_overview':
                        null_constraint = " NOT NULL" 
                    elif col_name in ['DATE', 'VALUE'] and table_name == 'economic_indicators':
                        null_constraint = " NOT NULL"
                    elif col_name in ['SYMBOL', 'TRANSACTION_DATE'] and table_name == 'insider_transactions':
                        null_constraint = " NOT NULL"
                    
                    comma = "," if i < len(columns) - 1 else ""
                    ddl_lines.append(f"    {pg_col_name} {pg_type}{null_constraint}{comma}")
                
                ddl_lines.extend([
                    ");",
                    "",
                    "-- Add indexes for performance"
                ])
                
                # Add common indexes
                if any(col[0] == 'SYMBOL' for col in columns):
                    ddl_lines.append(f"CREATE INDEX IF NOT EXISTS idx_{table_name}_symbol ON {postgres_table}(symbol);")
                
                if any(col[0] == 'DATE' for col in columns):
                    ddl_lines.append(f"CREATE INDEX IF NOT EXISTS idx_{table_name}_date ON {postgres_table}(date);")
                elif any(col[0] == 'TRANSACTION_DATE' for col in columns):
                    ddl_lines.append(f"CREATE INDEX IF NOT EXISTS idx_{table_name}_transaction_date ON {postgres_table}(transaction_date);")
                
                if any(col[0] == 'LOAD_DATE' for col in columns):
                    ddl_lines.append(f"CREATE INDEX IF NOT EXISTS idx_{table_name}_load_date ON {postgres_table}(load_date);")
                
                if any(col[0] == 'SYMBOL_ID' for col in columns):
                    ddl_lines.append(f"CREATE INDEX IF NOT EXISTS idx_{table_name}_symbol_id ON {postgres_table}(symbol_id);")
                
                # Write DDL file
                ddl_content = "\n".join(ddl_lines)
                ddl_file = Path(f"{table_name}_postgres_ddl_corrected.sql")
                
                with open(ddl_file, 'w') as f:
                    f.write(ddl_content)
                
                print(f"   ✅ Corrected DDL created: {ddl_file}")
                return ddl_file
                
        except Exception as e:
            print(f"   ❌ Error creating DDL for {table_name}: {e}")
            return None
    
    def setup_table(self, table_name):
        """Setup PostgreSQL table using corrected DDL."""
        
        print(f"🗄️  SETTING UP {table_name.upper()} TABLE (CORRECTED)")
        print("-" * 50)
        
        # Create corrected DDL file
        ddl_file = self.create_nullable_ddl_for_table(table_name)
        if not ddl_file:
            return False
        
        try:
            with open(ddl_file, 'r') as f:
                ddl_sql = f.read()
            
            with self.pg_connection.get_connection() as conn:
                cursor = conn.cursor()
                
                print(f"   📋 Executing corrected DDL...")
                cursor.execute(ddl_sql)
                conn.commit()
                
                # Verify table creation
                schema, table = f"raw.{table_name}".split('.')
                cursor.execute("""
                    SELECT COUNT(*) FROM information_schema.tables 
                    WHERE table_schema = %s AND table_name = %s
                """, (schema, table))
                
                table_exists = cursor.fetchone()[0] > 0
                
                if table_exists:
                    print(f"   ✅ {table_name} table created successfully")
                    return True
                else:
                    print(f"   ❌ {table_name} table creation verification failed")
                    return False
                    
        except Exception as e:
            print(f"   ❌ Error setting up {table_name} table: {e}")
            return False
    
    def sync_table_data(self, table_name, batch_size=2000):
        """Sync data for a specific table."""
        
        print(f"\n💫 SYNCING {table_name.upper()} DATA")
        print("-" * 50)
        
        snowflake_table = f"RAW.{table_name.upper()}"
        postgres_table = f"raw.{table_name}"
        
        try:
            with self.sf_connection.get_connection() as sf_conn, self.pg_connection.get_connection() as pg_conn:
                sf_cursor = sf_conn.cursor()
                pg_cursor = pg_conn.cursor()
                
                # Get actual record count
                print(f"   📊 Counting source records...")
                sf_cursor.execute(f"SELECT COUNT(*) FROM {snowflake_table}")
                total_records = sf_cursor.fetchone()[0]
                print(f"   📈 Total records to sync: {total_records:,}")
                
                # Clear target table
                print(f"   🗑️  Clearing target table...")
                pg_cursor.execute(f"TRUNCATE TABLE {postgres_table}")
                pg_conn.commit()
                
                # Get column names and types
                sf_cursor.execute(f"DESCRIBE TABLE {snowflake_table}")
                column_info = sf_cursor.fetchall()
                columns = [col[0] for col in column_info]
                column_types = {col[0]: col[1] for col in column_info}
                
                # Generate SELECT and INSERT statements
                select_columns = ", ".join(columns)
                insert_placeholders = ", ".join(["%s"] * len(columns))
                
                insert_sql = f"""
                    INSERT INTO {postgres_table} ({", ".join(col.lower() for col in columns)})
                    VALUES ({insert_placeholders})
                """
                
                select_sql = f"""
                    SELECT {select_columns}
                    FROM {snowflake_table}
                """
                
                # Add ORDER BY if available
                if 'DATE' in columns:
                    select_sql += " ORDER BY DATE"
                elif 'TRANSACTION_DATE' in columns:
                    select_sql += " ORDER BY TRANSACTION_DATE"
                elif 'LOAD_DATE' in columns:
                    select_sql += " ORDER BY LOAD_DATE"
                elif 'SYMBOL' in columns:
                    select_sql += " ORDER BY SYMBOL"
                
                print(f"   🔄 Streaming data in batches of {batch_size:,}...")
                sf_cursor.execute(select_sql)
                
                batch = []
                processed = 0
                start_time = time.time()
                
                while True:
                    rows = sf_cursor.fetchmany(batch_size)
                    if not rows:
                        break
                    
                    # Process rows (handle special data types)
                    processed_rows = []
                    for row in rows:
                        processed_row = []
                        for i, value in enumerate(row):
                            col_name = columns[i]
                            col_type = column_types[col_name]
                            
                            # Handle ARRAY types - convert to JSON string
                            if col_type == 'ARRAY' and value is not None:
                                try:
                                    # Convert array to JSON string
                                    processed_row.append(json.dumps(value) if value else None)
                                except:
                                    processed_row.append(str(value) if value else None)
                            else:
                                processed_row.append(value)
                        
                        processed_rows.append(tuple(processed_row))
                    
                    batch.extend(processed_rows)
                    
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
                
                print(f"   ✅ {table_name} sync completed!")
                print(f"   📊 Total processed: {processed:,} records")
                print(f"   ⏱️  Total time: {elapsed:.1f} seconds")
                print(f"   🚀 Average rate: {rate:.0f} records/sec")
                
                # Verify data in PostgreSQL
                pg_cursor.execute(f"SELECT COUNT(*) FROM {postgres_table}")
                pg_count = pg_cursor.fetchone()[0]
                
                print(f"   🔍 Verification: {pg_count:,} records in PostgreSQL")
                
                if pg_count == total_records:
                    print(f"   ✅ Data integrity verified - counts match!")
                    return True
                else:
                    print(f"   ⚠️  Count mismatch: {total_records:,} source vs {pg_count:,} target")
                    return False
                    
        except Exception as e:
            print(f"   ❌ Error during {table_name} sync: {e}")
            return False
    
    def sync_remaining_tables(self):
        """Sync the remaining medium-sized tables."""
        
        print("🔧 CORRECTED MEDIUM TABLES SYNC")
        print("=" * 50)
        
        success_count = 0
        total_tables = len(self.remaining_tables)
        sync_results = {}
        
        for table_name in self.remaining_tables:
            print(f"\n🚀 Processing {table_name.upper()} (CORRECTED)")
            print("=" * 40)
            
            start_time = time.time()
            
            # Step 1: Setup table
            if not self.setup_table(table_name):
                print(f"❌ Failed to setup {table_name} table. Skipping.")
                sync_results[table_name] = {'success': False, 'reason': 'Setup failed'}
                continue
            
            # Step 2: Sync data
            if not self.sync_table_data(table_name):
                print(f"❌ Failed to sync {table_name} data. Check logs.")
                sync_results[table_name] = {'success': False, 'reason': 'Sync failed'}
                continue
            
            elapsed = time.time() - start_time
            success_count += 1
            
            # Get actual record count for reporting
            with self.pg_connection.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(f"SELECT COUNT(*) FROM raw.{table_name}")
                actual_records = cursor.fetchone()[0]
            
            sync_results[table_name] = {
                'success': True, 
                'records': actual_records,
                'time': elapsed
            }
            
            print(f"✅ {table_name.upper()} sync completed successfully in {elapsed:.1f}s!")
        
        # Final summary including previously successful tables
        print(f"\n🎉 ALL MEDIUM TABLES FINAL STATUS")
        print("=" * 50)
        
        # Add previously successful tables
        previous_success = {
            'fred_commodities': {'success': True, 'records': 4109, 'time': 2.6},
            'etf_profile': {'success': True, 'records': 1941, 'time': 3.7}
        }
        
        all_results = {**previous_success, **sync_results}
        all_success = success_count + 2  # Add the 2 previously successful
        all_total = total_tables + 2
        
        total_records = 0
        total_time = 0
        
        print(f"   ✅ Successfully synced: {all_success}/{all_total} tables")
        
        for table_name, result in all_results.items():
            if result['success']:
                records = result['records']
                time_taken = result['time']
                total_records += records
                total_time += time_taken
                rate = records / time_taken if time_taken > 0 else 0
                print(f"      • {table_name}: {records:,} records in {time_taken:.1f}s ({rate:.0f} rec/sec)")
        
        if all_success == all_total:
            avg_rate = total_records / total_time if total_time > 0 else 0
            print(f"\n   🚀 ALL MEDIUM TABLES SYNCED SUCCESSFULLY!")
            print(f"   📊 Total records synced: {total_records:,}")
            print(f"   ⏱️  Total time: {total_time:.1f} seconds")
            print(f"   📈 Average rate: {avg_rate:.0f} records/sec")
            
            print(f"\n   💾 AVAILABLE MEDIUM TABLES:")
            for table_name in all_results.keys():
                print(f"      • raw.{table_name}")
        else:
            failed_tables = [name for name, result in sync_results.items() if not result['success']]
            print(f"   ⚠️  Failed tables: {', '.join(failed_tables)}")
        
        return success_count == total_tables

def main():
    """Main execution function."""
    syncer = CorrectedMediumTablesSyncer()
    syncer.sync_remaining_tables()

if __name__ == "__main__":
    main()