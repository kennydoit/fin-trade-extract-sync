#!/usr/bin/env python3
"""
Sync both CASH_FLOW and INCOME_STATEMENT tables from Snowflake to PostgreSQL.
Comprehensive migration of financial statements data.
"""

import time
import psycopg2
from pathlib import Path
from src.sync_engine.config import Config
from src.sync_engine.database import SnowflakeConnection, PostgreSQLConnection

class FinancialTablesSyncer:
    """Syncer for financial tables (cash_flow, income_statement)."""
    
    def __init__(self):
        self.config = Config()
        self.sf_connection = SnowflakeConnection(self.config)
        self.pg_connection = PostgreSQLConnection(self.config)
        
        # Table configurations
        self.tables_config = {
            'cash_flow': {
                'snowflake_table': 'RAW.CASH_FLOW',
                'postgres_table': 'raw.cash_flow',
                'ddl_file': 'cash_flow_postgres_ddl.sql',
                'columns': 33
            },
            'income_statement': {
                'snowflake_table': 'RAW.INCOME_STATEMENT', 
                'postgres_table': 'raw.income_statement',
                'ddl_file': 'income_statement_postgres_ddl.sql',
                'columns': 30
            }
        }
    
    def setup_table(self, table_name):
        """Setup PostgreSQL table using DDL file."""
        
        print(f"🗄️  SETTING UP {table_name.upper()} TABLE")
        print("-" * 50)
        
        try:
            config = self.tables_config[table_name]
            ddl_file = Path(config['ddl_file'])
            
            if not ddl_file.exists():
                print(f"❌ DDL file not found: {ddl_file}")
                return False
                
            with open(ddl_file, 'r') as f:
                ddl_sql = f.read()
            
            with self.pg_connection.get_connection() as conn:
                cursor = conn.cursor()
                
                print(f"   📋 Executing DDL for {table_name}...")
                cursor.execute(ddl_sql)
                conn.commit()
                
                # Verify table creation
                schema, table = config['postgres_table'].split('.')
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
    
    def get_snowflake_columns(self, table_name):
        """Get column names from Snowflake table."""
        
        config = self.tables_config[table_name]
        
        with self.sf_connection.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(f"DESCRIBE TABLE {config['snowflake_table']}")
            columns = cursor.fetchall()
            return [col[0] for col in columns]
    
    def sync_table_data(self, table_name, batch_size=1000):
        """Sync data for a specific financial table."""
        
        print(f"\n💫 SYNCING {table_name.upper()} DATA")
        print("-" * 50)
        
        config = self.tables_config[table_name]
        
        try:
            with self.sf_connection.get_connection() as sf_conn, self.pg_connection.get_connection() as pg_conn:
                sf_cursor = sf_conn.cursor()
                pg_cursor = pg_conn.cursor()
                
                # Get total count
                print(f"   📊 Counting source records...")
                sf_cursor.execute(f"SELECT COUNT(*) FROM {config['snowflake_table']}")
                total_records = sf_cursor.fetchone()[0]
                print(f"   📈 Total records to sync: {total_records:,}")
                
                # Clear target table
                print(f"   🗑️  Clearing target table...")
                pg_cursor.execute(f"TRUNCATE TABLE {config['postgres_table']}")
                pg_conn.commit()
                
                # Get column names dynamically
                columns = self.get_snowflake_columns(table_name)
                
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
    
    def verify_table_results(self, table_name):
        """Verify sync results for a specific table."""
        
        print(f"\n🔍 VERIFYING {table_name.upper()} RESULTS")
        print("-" * 50)
        
        config = self.tables_config[table_name]
        
        try:
            with self.pg_connection.get_connection() as conn:
                cursor = conn.cursor()
                
                # Basic count
                cursor.execute(f"SELECT COUNT(*) FROM {config['postgres_table']}")
                total_count = cursor.fetchone()[0]
                print(f"   📊 Total records: {total_count:,}")
                
                # Date range
                cursor.execute(f"SELECT MIN(fiscal_date_ending), MAX(fiscal_date_ending) FROM {config['postgres_table']}")
                min_date, max_date = cursor.fetchone()
                print(f"   📅 Date range: {min_date} to {max_date}")
                
                # Unique companies
                cursor.execute(f"SELECT COUNT(DISTINCT symbol) FROM {config['postgres_table']}")
                unique_symbols = cursor.fetchone()[0]
                print(f"   🏢 Unique companies: {unique_symbols:,}")
                
                # Recent data (2025)
                cursor.execute(f"""
                    SELECT COUNT(DISTINCT symbol) as symbols, COUNT(*) as records
                    FROM {config['postgres_table']} 
                    WHERE fiscal_date_ending >= '2025-01-01'
                """)
                recent_symbols, recent_records = cursor.fetchone()
                print(f"   📈 2025 data: {recent_symbols:,} symbols, {recent_records:,} records")
                
                # Sample records
                cursor.execute(f"""
                    SELECT symbol, fiscal_date_ending, period_type 
                    FROM {config['postgres_table']} 
                    ORDER BY fiscal_date_ending DESC 
                    LIMIT 3
                """)
                samples = cursor.fetchall()
                print(f"   📝 Recent samples:")
                for symbol, date, period in samples:
                    print(f"      {symbol} - {date} ({period})")
                
                return True
                
        except Exception as e:
            print(f"   ❌ Error during {table_name} verification: {e}")
            return False
    
    def sync_all_tables(self):
        """Sync all financial tables."""
        
        print("🎯 FINANCIAL TABLES SYNC PROCESS")
        print("=" * 60)
        
        success_count = 0
        total_tables = len(self.tables_config)
        
        for table_name in self.tables_config.keys():
            print(f"\n🚀 Processing {table_name.upper()}")
            print("=" * 40)
            
            # Step 1: Setup table
            if not self.setup_table(table_name):
                print(f"❌ Failed to setup {table_name} table. Skipping.")
                continue
            
            # Step 2: Sync data
            if not self.sync_table_data(table_name):
                print(f"❌ Failed to sync {table_name} data. Check logs.")
                continue
            
            # Step 3: Verify results
            if not self.verify_table_results(table_name):
                print(f"❌ Failed to verify {table_name} results.")
                continue
            
            success_count += 1
            print(f"✅ {table_name.upper()} sync completed successfully!")
        
        # Final summary
        print(f"\n🎉 FINANCIAL TABLES SYNC SUMMARY")
        print("=" * 50)
        print(f"   ✅ Successfully synced: {success_count}/{total_tables} tables")
        
        if success_count == total_tables:
            print(f"   🚀 ALL FINANCIAL TABLES SYNCED SUCCESSFULLY!")
            print(f"   📊 Available tables:")
            for table_name in self.tables_config.keys():
                print(f"      • raw.{table_name}")
            print(f"   💰 Ready for comprehensive financial analysis!")
        else:
            failed_tables = [name for name in self.tables_config.keys()]
            print(f"   ⚠️  Some tables failed to sync")
            print(f"   🔧 Check logs and retry failed tables")
        
        return success_count == total_tables

def main():
    """Main execution function."""
    syncer = FinancialTablesSyncer()
    syncer.sync_all_tables()

if __name__ == "__main__":
    main()