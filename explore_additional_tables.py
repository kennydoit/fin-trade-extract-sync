#!/usr/bin/env python3
"""
Explore the next batch of tables to understand their structure and plan migration.
"""

from src.sync_engine.config import Config
from src.sync_engine.database import SnowflakeConnection

def explore_additional_tables():
    """Explore the additional tables for migration planning."""
    
    print("🔍 EXPLORING ADDITIONAL TABLES FOR MIGRATION")
    print("=" * 60)
    
    config = Config()
    sf_connection = SnowflakeConnection(config)
    
    # Medium-sized tables to explore first
    medium_tables = [
        'INSIDER_TRANSACTIONS',
        'ETF_PROFILE', 
        'ECONOMIC_INDICATORS',
        'FRED_COMMODITIES',
        'COMPANY_OVERVIEW',
        'ETL_WATERMARKS'
    ]
    
    # Large tables (>2GB) to explore separately
    large_tables = [
        'EARNINGS_CALL_TRANSCRIPT',
        'TIME_SERIES_DAILY_ADJUSTED'
    ]
    
    try:
        with sf_connection.get_connection() as conn:
            cursor = conn.cursor()
            
            print("📊 MEDIUM-SIZED TABLES ANALYSIS")
            print("-" * 40)
            
            for table_name in medium_tables:
                print(f"\n🔍 {table_name}:")
                
                try:
                    # Get column count and structure
                    cursor.execute(f"DESCRIBE TABLE RAW.{table_name}")
                    columns = cursor.fetchall()
                    
                    # Get record count
                    cursor.execute(f"SELECT COUNT(*) FROM RAW.{table_name}")
                    record_count = cursor.fetchone()[0]
                    
                    # Get date range if fiscal_date_ending exists
                    date_info = "No date column"
                    try:
                        cursor.execute(f"SELECT MIN(fiscal_date_ending), MAX(fiscal_date_ending) FROM RAW.{table_name}")
                        min_date, max_date = cursor.fetchone()
                        if min_date and max_date:
                            date_info = f"{min_date} to {max_date}"
                    except:
                        try:
                            cursor.execute(f"SELECT MIN(date), MAX(date) FROM RAW.{table_name}")
                            min_date, max_date = cursor.fetchone()
                            if min_date and max_date:
                                date_info = f"{min_date} to {max_date}"
                        except:
                            pass
                    
                    # Sample a few records to understand structure
                    cursor.execute(f"SELECT * FROM RAW.{table_name} LIMIT 3")
                    sample_records = cursor.fetchmany(3)
                    
                    print(f"   📊 Records: {record_count:,}")
                    print(f"   📋 Columns: {len(columns)}")
                    print(f"   📅 Date Range: {date_info}")
                    print(f"   💾 Est. Size: {record_count * len(columns) * 50 / 1024 / 1024:.1f} MB")
                    
                    # Show column structure
                    print(f"   🏗️  Column Structure:")
                    for i, (col_name, col_type, nullable, default, *extra) in enumerate(columns[:10], 1):  # First 10 columns
                        print(f"      {i:2d}. {col_name:<30} ({col_type})")
                    
                    if len(columns) > 10:
                        print(f"      ... and {len(columns) - 10} more columns")
                    
                except Exception as e:
                    print(f"   ❌ Error exploring {table_name}: {e}")
            
            print(f"\n📊 LARGE TABLES ANALYSIS (>2GB)")
            print("-" * 40)
            
            for table_name in large_tables:
                print(f"\n🔍 {table_name} (Large Dataset):")
                
                try:
                    # Get column count and structure  
                    cursor.execute(f"DESCRIBE TABLE RAW.{table_name}")
                    columns = cursor.fetchall()
                    
                    # Get record count
                    cursor.execute(f"SELECT COUNT(*) FROM RAW.{table_name}")
                    record_count = cursor.fetchone()[0]
                    
                    # Get approximate size
                    estimated_size_gb = record_count * len(columns) * 100 / 1024 / 1024 / 1024
                    
                    print(f"   📊 Records: {record_count:,}")
                    print(f"   📋 Columns: {len(columns)}")
                    print(f"   💾 Est. Size: {estimated_size_gb:.1f} GB")
                    print(f"   ⚡ Est. Sync Time: {record_count / 8000 / 60:.1f} minutes at 8K records/sec")
                    
                    # Show key columns only for large tables
                    print(f"   🏗️  Key Columns (first 8):")
                    for i, (col_name, col_type, nullable, default, *extra) in enumerate(columns[:8], 1):
                        print(f"      {i:2d}. {col_name:<30} ({col_type})")
                    
                    if len(columns) > 8:
                        print(f"      ... and {len(columns) - 8} more columns")
                    
                except Exception as e:
                    print(f"   ❌ Error exploring {table_name}: {e}")
                    
    except Exception as e:
        print(f"❌ Error connecting to Snowflake: {e}")

def create_migration_plan():
    """Create a migration plan based on table sizes."""
    
    print(f"\n🎯 MIGRATION STRATEGY RECOMMENDATION")
    print("=" * 50)
    
    print(f"""
📋 RECOMMENDED MIGRATION ORDER:

🥇 PHASE 1 - MEDIUM TABLES (Quick Wins):
   1. ETL_WATERMARKS (likely small metadata table)
   2. COMPANY_OVERVIEW (company profiles)  
   3. ECONOMIC_INDICATORS (macro data)
   4. FRED_COMMODITIES (commodities data)
   5. ETF_PROFILE (ETF information)
   6. INSIDER_TRANSACTIONS (trading activity)

🥈 PHASE 2 - LARGE TABLES (Planned Execution):
   7. TIME_SERIES_DAILY_ADJUSTED (>2GB - daily prices)
   8. EARNINGS_CALL_TRANSCRIPT (>2GB - text data)

💡 OPTIMIZATION STRATEGIES:

For Medium Tables:
   • Use existing high-performance sync engine
   • Batch size: 1,000-5,000 records
   • Expected completion: 5-15 minutes each

For Large Tables (>2GB):
   • Increase batch size to 10,000 records  
   • Consider parallel processing
   • Implement progress checkpointing
   • Schedule during off-peak hours
   • Expected completion: 30-90 minutes each

🛠️  TECHNICAL APPROACH:
   • Reuse proven sync engine architecture
   • Create table-specific DDL files
   • Implement data type mapping
   • Add specialized error handling for large datasets
   • Monitor memory usage and connection stability
""")

def main():
    """Main execution."""
    explore_additional_tables()
    create_migration_plan()

if __name__ == "__main__":
    main()