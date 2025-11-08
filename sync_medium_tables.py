#!/usr/bin/env python3
"""
Sync medium-sized tables: ETL_WATERMARKS, COMPANY_OVERVIEW, ECONOMIC_INDICATORS, 
FRED_COMMODITIES, ETF_PROFILE, and INSIDER_TRANSACTIONS.
"""

import time
import json
from pathlib import Path
from src.sync_engine.config import Config
from src.sync_engine.database import SnowflakeConnection, PostgreSQLConnection

class MediumTablesSyncer:
    """Syncer for medium-sized tables."""
    
    def __init__(self):
        self.config = Config()
        self.sf_connection = SnowflakeConnection(self.config)
        self.pg_connection = PostgreSQLConnection(self.config)
        
        # Table configurations in order of complexity (simple to complex)
        self.tables_config = {
            'fred_commodities': {
                'snowflake_table': 'RAW.FRED_COMMODITIES',
                'postgres_table': 'raw.fred_commodities',
                'expected_records': 4109,
                'columns': 5,
                'has_arrays': False
            },
            'etl_watermarks': {
                'snowflake_table': 'RAW.ETL_WATERMARKS', 
                'postgres_table': 'raw.etl_watermarks',
                'expected_records': 167288,
                'columns': 16,
                'has_arrays': False
            },
            'company_overview': {
                'snowflake_table': 'RAW.COMPANY_OVERVIEW',
                'postgres_table': 'raw.company_overview', 
                'expected_records': 1309,
                'columns': 18,
                'has_arrays': False
            },
            'etf_profile': {
                'snowflake_table': 'RAW.ETF_PROFILE',
                'postgres_table': 'raw.etf_profile',
                'expected_records': 1941,
                'columns': 11,
                'has_arrays': True  # Has ARRAY columns
            },
            'economic_indicators': {
                'snowflake_table': 'RAW.ECONOMIC_INDICATORS',
                'postgres_table': 'raw.economic_indicators',
                'expected_records': 231562,
                'columns': 10,
                'has_arrays': False
            },
            'insider_transactions': {
                'snowflake_table': 'RAW.INSIDER_TRANSACTIONS',
                'postgres_table': 'raw.insider_transactions',
                'expected_records': 5859966,
                'columns': 9,
                'has_arrays': False
            }
        }
    
    def create_ddl_for_table(self, table_name):
        """Create PostgreSQL DDL for a specific table."""
        
        print(f"   📋 Generating DDL for {table_name}...")
        
        try:
            config = self.tables_config[table_name]
            
            with self.sf_connection.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(f"DESCRIBE TABLE {config['snowflake_table']}")
                columns = cursor.fetchall()
                
                # Generate PostgreSQL DDL
                ddl_lines = [
                    f"-- PostgreSQL DDL for {config['snowflake_table']} sync",
                    f"-- Auto-generated DDL",
                    "",
                    "CREATE SCHEMA IF NOT EXISTS raw;",
                    "",
                    f"DROP TABLE IF EXISTS {config['postgres_table']} CASCADE;",
                    "",
                    f"CREATE TABLE {config['postgres_table']} ("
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
                    elif col_type == 'FLOAT':
                        pg_type = 'DOUBLE PRECISION'
                    elif col_type == 'ARRAY':
                        pg_type = 'JSONB'  # Store arrays as JSONB
                    else:
                        pg_type = 'TEXT'  # Default fallback
                    
                    # Determine nullability
                    null_constraint = "" if nullable == 'Y' else " NOT NULL"
                    
                    # Handle special cases for key columns
                    if col_name in ['SYMBOL', 'DATE', 'LOAD_DATE'] and nullable == 'N':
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
                    ddl_lines.append(f"CREATE INDEX IF NOT EXISTS idx_{table_name}_symbol ON {config['postgres_table']}(symbol);")
                
                if any(col[0] == 'DATE' for col in columns):
                    ddl_lines.append(f"CREATE INDEX IF NOT EXISTS idx_{table_name}_date ON {config['postgres_table']}(date);")
                
                if any(col[0] == 'LOAD_DATE' for col in columns):
                    ddl_lines.append(f"CREATE INDEX IF NOT EXISTS idx_{table_name}_load_date ON {config['postgres_table']}(load_date);")
                
                if any(col[0] == 'SYMBOL_ID' for col in columns):
                    ddl_lines.append(f"CREATE INDEX IF NOT EXISTS idx_{table_name}_symbol_id ON {config['postgres_table']}(symbol_id);")
                
                # Write DDL file
                ddl_content = "\n".join(ddl_lines)
                ddl_file = Path(f"{table_name}_postgres_ddl.sql")
                
                with open(ddl_file, 'w') as f:
                    f.write(ddl_content)
                
                print(f"   ✅ DDL created: {ddl_file}")
                return ddl_file
                
        except Exception as e:
            print(f"   ❌ Error creating DDL for {table_name}: {e}")
            return None
    
    def setup_table(self, table_name):
        """Setup PostgreSQL table using auto-generated DDL."""
        
        print(f"🗄️  SETTING UP {table_name.upper()} TABLE")
        print("-" * 50)
        
        # Create DDL file
        ddl_file = self.create_ddl_for_table(table_name)
        if not ddl_file:
            return False
        
        try:
            with open(ddl_file, 'r') as f:
                ddl_sql = f.read()
            
            with self.pg_connection.get_connection() as conn:
                cursor = conn.cursor()
                
                print(f"   📋 Executing DDL...")
                cursor.execute(ddl_sql)
                conn.commit()
                
                # Verify table creation
                schema, table = self.tables_config[table_name]['postgres_table'].split('.')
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
        
        config = self.tables_config[table_name]
        
        try:
            with self.sf_connection.get_connection() as sf_conn, self.pg_connection.get_connection() as pg_conn:
                sf_cursor = sf_conn.cursor()
                pg_cursor = pg_conn.cursor()
                
                # Get actual record count
                print(f"   📊 Counting source records...")
                sf_cursor.execute(f"SELECT COUNT(*) FROM {config['snowflake_table']}")
                total_records = sf_cursor.fetchone()[0]
                print(f"   📈 Total records to sync: {total_records:,}")
                
                # Clear target table
                print(f"   🗑️  Clearing target table...")
                pg_cursor.execute(f"TRUNCATE TABLE {config['postgres_table']}")
                pg_conn.commit()
                
                # Get column names and types
                sf_cursor.execute(f"DESCRIBE TABLE {config['snowflake_table']}")
                column_info = sf_cursor.fetchall()
                columns = [col[0] for col in column_info]
                column_types = {col[0]: col[1] for col in column_info}
                
                # Generate SELECT and INSERT statements
                select_columns = ", ".join(columns)
                insert_placeholders = ", ".join(["%s"] * len(columns))
                
                insert_sql = f"""
                    INSERT INTO {config['postgres_table']} ({", ".join(col.lower() for col in columns)})
                    VALUES ({insert_placeholders})
                """
                
                select_sql = f"""
                    SELECT {select_columns}
                    FROM {config['snowflake_table']}
                """
                
                # Add ORDER BY if available
                if 'DATE' in columns:
                    select_sql += " ORDER BY DATE"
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
                pg_cursor.execute(f"SELECT COUNT(*) FROM {config['postgres_table']}")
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
    
    def sync_all_medium_tables(self):
        """Sync all medium-sized tables."""
        
        print("🎯 MEDIUM TABLES SYNC PROCESS")
        print("=" * 60)
        
        success_count = 0
        total_tables = len(self.tables_config)
        sync_results = {}
        
        for table_name in self.tables_config.keys():
            print(f"\n🚀 Processing {table_name.upper()}")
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
            sync_results[table_name] = {
                'success': True, 
                'records': self.tables_config[table_name]['expected_records'],
                'time': elapsed
            }
            
            print(f"✅ {table_name.upper()} sync completed successfully in {elapsed:.1f}s!")
        
        # Final summary
        print(f"\n🎉 MEDIUM TABLES SYNC SUMMARY")
        print("=" * 50)
        print(f"   ✅ Successfully synced: {success_count}/{total_tables} tables")
        
        total_records = 0
        total_time = 0
        
        for table_name, result in sync_results.items():
            if result['success']:
                records = result['records']
                time_taken = result['time']
                total_records += records
                total_time += time_taken
                rate = records / time_taken if time_taken > 0 else 0
                print(f"      • {table_name}: {records:,} records in {time_taken:.1f}s ({rate:.0f} rec/sec)")
        
        if success_count == total_tables:
            avg_rate = total_records / total_time if total_time > 0 else 0
            print(f"\n   🚀 ALL MEDIUM TABLES SYNCED SUCCESSFULLY!")
            print(f"   📊 Total records synced: {total_records:,}")
            print(f"   ⏱️  Total time: {total_time:.1f} seconds")
            print(f"   📈 Average rate: {avg_rate:.0f} records/sec")
        else:
            failed_tables = [name for name, result in sync_results.items() if not result['success']]
            print(f"   ⚠️  Failed tables: {', '.join(failed_tables)}")
            print(f"   🔧 Check logs and retry failed tables")
        
        return success_count == total_tables

def main():
    """Main execution function."""
    syncer = MediumTablesSyncer()
    syncer.sync_all_medium_tables()

if __name__ == "__main__":
    main()