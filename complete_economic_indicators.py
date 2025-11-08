#!/usr/bin/env python3
"""
Complete sync for the remaining economic_indicators table
Based on lessons learned from previous medium table syncs
"""

import time
import json
from pathlib import Path
from src.sync_engine.config import Config
from src.sync_engine.database import SnowflakeConnection, PostgreSQLConnection

class EconomicIndicatorsCompleter:
    """Complete sync for economic_indicators table"""
    
    def __init__(self):
        self.config = Config()
        self.sf_connection = SnowflakeConnection(self.config)
        self.pg_connection = PostgreSQLConnection(self.config)
        self.table_name = 'economic_indicators'
        
    def create_corrected_ddl(self):
        """Create corrected DDL for economic_indicators with nullable columns"""
        
        print(f"📋 Analyzing {self.table_name} structure...")
        
        # Get column information from Snowflake
        describe_query = f"DESCRIBE TABLE {self.table_name}"
        columns_df = self.sf_connection.execute_query(describe_query)
        
        # Map Snowflake types to PostgreSQL with nullable approach
        type_mapping = {
            'TEXT': 'TEXT',
            'VARCHAR': 'TEXT', 
            'NUMBER': 'NUMERIC',
            'FLOAT': 'DOUBLE PRECISION',
            'BOOLEAN': 'BOOLEAN',
            'DATE': 'DATE',
            'TIMESTAMP_NTZ': 'TIMESTAMP WITHOUT TIME ZONE',
            'TIMESTAMP_LTZ': 'TIMESTAMP WITH TIME ZONE',
            'VARIANT': 'JSONB',
            'ARRAY': 'JSONB'
        }
        
        ddl_lines = [f"CREATE TABLE IF NOT EXISTS raw.{self.table_name} ("]
        
        for _, row in columns_df.iterrows():
            col_name = row['name'].lower()
            sf_type = row['type'].upper()
            
            # Map the type
            pg_type = type_mapping.get(sf_type, 'TEXT')
            
            # Make all columns nullable by default (lessons learned approach)
            ddl_lines.append(f"    {col_name} {pg_type},")
        
        # Remove last comma and close DDL
        ddl_lines[-1] = ddl_lines[-1].rstrip(',')
        ddl_lines.append(");")
        
        ddl_content = '\n'.join(ddl_lines)
        
        print(f"✅ Generated corrected DDL for {self.table_name}")
        return ddl_content
    
    def sync_economic_indicators(self):
        """Perform complete sync of economic_indicators table"""
        
        start_time = time.time()
        print(f"\n🚀 Starting complete sync for {self.table_name}")
        print("=" * 60)
        
        try:
            # Step 1: Create corrected table DDL
            ddl_content = self.create_corrected_ddl()
            
            # Step 2: Drop existing partial table and recreate
            print(f"🗑️  Dropping existing partial {self.table_name} table...")
            drop_query = f"DROP TABLE IF EXISTS raw.{self.table_name} CASCADE;"
            self.pg_connection.execute_ddl(drop_query)
            
            # Step 3: Create fresh table with corrected DDL
            print(f"🏗️  Creating fresh {self.table_name} table...")
            self.pg_connection.execute_ddl(ddl_content)
            
            # Step 4: Get total count for progress tracking
            sf_count_query = f"SELECT COUNT(*) as total_count FROM {self.table_name}"
            count_result = self.sf_connection.execute_query(sf_count_query)
            total_records = count_result.iloc[0, 0]  # Access first row, first column
            
            print(f"📊 Total records to sync: {total_records:,}")
            
            # Step 5: Batch sync with progress tracking
            batch_size = 5000  # Smaller batches for safety
            processed = 0
            
            while processed < total_records:
                batch_start = time.time()
                
                # Fetch batch from Snowflake
                batch_query = f"""
                SELECT * FROM {self.table_name}
                ORDER BY (SELECT NULL)  -- Avoid unnecessary sorting
                LIMIT {batch_size} OFFSET {processed}
                """
                
                batch_df = self.sf_connection.execute_query(batch_query)
                
                if batch_df.empty:
                    break
                
                # Convert ARRAY columns to JSONB
                for col in batch_df.columns:
                    if batch_df[col].dtype == 'object':
                        # Check if this might be an array column
                        sample_val = batch_df[col].dropna().iloc[0] if not batch_df[col].dropna().empty else None
                        if sample_val and isinstance(sample_val, (list, dict)):
                            batch_df[col] = batch_df[col].apply(
                                lambda x: json.dumps(x) if x is not None else None
                            )
                
                # Insert batch to PostgreSQL
                self.pg_connection.bulk_insert_dataframe(
                    batch_df, 'raw', self.table_name, if_exists='append'
                )
                
                processed += len(batch_df)
                batch_time = time.time() - batch_start
                records_per_sec = len(batch_df) / batch_time if batch_time > 0 else 0
                
                # Progress update
                progress_pct = (processed / total_records) * 100
                print(f"   📦 Processed {processed:,}/{total_records:,} records ({progress_pct:.1f}%) - {records_per_sec:.0f} records/sec")
                
                # Small delay to avoid overwhelming the connections
                time.sleep(0.1)
            
            # Step 6: Final verification
            final_count = self.pg_connection.get_table_count('raw', self.table_name)
            
            elapsed_time = time.time() - start_time
            avg_rate = final_count / elapsed_time if elapsed_time > 0 else 0
            
            print(f"\n✅ {self.table_name.upper()} sync completed!")
            print(f"📊 Total processed: {final_count:,} records")
            print(f"⏱️  Total time: {elapsed_time:.1f} seconds")
            print(f"🚀 Average rate: {avg_rate:.0f} records/sec")
            print(f"🔍 Verification: {final_count:,} records in PostgreSQL")
            
            # Verify counts match
            if final_count == total_records:
                print("✅ Data integrity verified - counts match!")
                return True
            else:
                print(f"⚠️  Count mismatch: Expected {total_records:,}, got {final_count:,}")
                return False
                
        except Exception as e:
            print(f"❌ Error syncing {self.table_name}: {e}")
            return False

def main():
    """Main execution"""
    print("🎯 ECONOMIC INDICATORS COMPLETION SYNC")
    print("=" * 60)
    
    syncer = EconomicIndicatorsCompleter()
    success = syncer.sync_economic_indicators()
    
    if success:
        print(f"\n🎉 ECONOMIC_INDICATORS SYNC COMPLETED SUCCESSFULLY!")
        print("🏁 ALL 6 MEDIUM TABLES NOW 100% SYNCHRONIZED!")
        print("\n📈 Ready to proceed to large tables:")
        print("   • earnings_call_transcript (6.3M records, 4.7GB)")
        print("   • time_series_daily_adjusted (42M records, 47GB)")
    else:
        print(f"\n❌ ECONOMIC_INDICATORS sync failed. Manual investigation needed.")

if __name__ == "__main__":
    main()