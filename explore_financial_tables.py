#!/usr/bin/env python3
"""
Explore RAW.CASH_FLOW and RAW.INCOME_STATEMENT tables for sync preparation.
"""

from src.sync_engine.config import Config
from src.sync_engine.database import SnowflakeConnection

def explore_financial_tables():
    """Explore both cash_flow and income_statement tables."""
    
    print("🔍 EXPLORING FINANCIAL TABLES FOR MIGRATION")
    print("=" * 70)
    
    tables_to_explore = ['CASH_FLOW', 'INCOME_STATEMENT']
    
    try:
        config = Config()
        sf_connection = SnowflakeConnection(config)
        
        with sf_connection.get_connection() as conn:
            cursor = conn.cursor()
            
            for table_name in tables_to_explore:
                print(f"\n📊 TABLE: RAW.{table_name}")
                print("-" * 50)
                
                try:
                    # Check if table exists and get structure
                    cursor.execute(f"DESCRIBE TABLE RAW.{table_name}")
                    columns = cursor.fetchall()
                    
                    print(f"   📋 STRUCTURE ({len(columns)} columns):")
                    for i, col in enumerate(columns[:10]):  # Show first 10 columns
                        col_name, col_type = col[0], col[1]
                        print(f"      {col_name:<35} {col_type}")
                    
                    if len(columns) > 10:
                        print(f"      ... and {len(columns) - 10} more columns")
                    
                    # Get record count
                    cursor.execute(f"SELECT COUNT(*) FROM RAW.{table_name}")
                    record_count = cursor.fetchone()[0]
                    print(f"   📈 RECORDS: {record_count:,}")
                    
                    if record_count > 0:
                        # Get date range
                        cursor.execute(f"""
                            SELECT 
                                MIN(FISCAL_DATE_ENDING) as min_date,
                                MAX(FISCAL_DATE_ENDING) as max_date
                            FROM RAW.{table_name}
                        """)
                        min_date, max_date = cursor.fetchone()
                        print(f"   📅 DATE RANGE: {min_date} to {max_date}")
                        
                        # Get unique symbols
                        cursor.execute(f"SELECT COUNT(DISTINCT SYMBOL) FROM RAW.{table_name}")
                        symbol_count = cursor.fetchone()[0]
                        print(f"   🏢 COMPANIES: {symbol_count:,}")
                        
                        # Sample data
                        cursor.execute(f"""
                            SELECT SYMBOL, FISCAL_DATE_ENDING, PERIOD_TYPE 
                            FROM RAW.{table_name} 
                            LIMIT 3
                        """)
                        samples = cursor.fetchall()
                        print(f"   📝 SAMPLES:")
                        for symbol, date, period in samples:
                            print(f"      {symbol} - {date} ({period})")
                        
                        # Check for NULL columns (like we did with balance_sheet)
                        print(f"   🔍 CHECKING FOR NULL VALUES...")
                        nullable_columns = []
                        
                        for col in columns:
                            col_name = col[0]
                            cursor.execute(f"SELECT COUNT(*) FROM RAW.{table_name} WHERE {col_name} IS NULL")
                            null_count = cursor.fetchone()[0]
                            
                            if null_count > 0:
                                null_percentage = (null_count / record_count) * 100
                                nullable_columns.append((col_name, null_count, null_percentage))
                        
                        print(f"      Columns with NULLs: {len(nullable_columns)}/{len(columns)}")
                        
                        # Show top nullable columns
                        nullable_columns.sort(key=lambda x: x[2], reverse=True)
                        for col_name, null_count, null_pct in nullable_columns[:5]:
                            print(f"      {col_name}: {null_pct:.1f}% NULLs")
                        
                        print(f"   ✅ Table ready for migration")
                        
                    else:
                        print(f"   ⚠️  Table is empty")
                    
                except Exception as e:
                    print(f"   ❌ Error exploring {table_name}: {e}")
                    
            return True
            
    except Exception as e:
        print(f"❌ Error connecting to Snowflake: {e}")
        return False

def generate_migration_plan():
    """Generate a migration plan for both tables."""
    
    print(f"\n🎯 MIGRATION PLAN")
    print("=" * 50)
    
    print(f"\n📋 RECOMMENDED APPROACH:")
    print(f"   1. Create sync scripts for each table")
    print(f"   2. Generate PostgreSQL DDL (handling NULLs)")
    print(f"   3. Run migrations in parallel or sequence")
    print(f"   4. Verify data integrity")
    print(f"   5. Create unified financial views")
    
    print(f"\n🚀 IMPLEMENTATION STEPS:")
    print(f"   1. Run this exploration script ✅")
    print(f"   2. Generate DDL for cash_flow")
    print(f"   3. Generate DDL for income_statement") 
    print(f"   4. Create sync scripts")
    print(f"   5. Execute migrations")
    print(f"   6. Create analytical views")
    
    print(f"\n💡 BENEFITS AFTER MIGRATION:")
    print(f"   • Complete financial statements in PostgreSQL")
    print(f"   • Cross-statement analysis capabilities")
    print(f"   • Unified financial reporting")
    print(f"   • Advanced analytics and ML ready")

if __name__ == "__main__":
    print("🚀 FINANCIAL TABLES MIGRATION PREPARATION")
    print("   Exploring CASH_FLOW and INCOME_STATEMENT tables...")
    
    if explore_financial_tables():
        generate_migration_plan()
    else:
        print("❌ Cannot proceed with migration - fix connection issues first")