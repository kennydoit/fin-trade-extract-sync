#!/usr/bin/env python3
"""
Debug cash flow column names to fix the sync issue.
"""

from src.sync_engine.config import Config
from src.sync_engine.database import SnowflakeConnection

def debug_cash_flow_columns():
    """Get exact column names from Snowflake cash flow table."""
    
    print("🔍 DEBUGGING CASH_FLOW COLUMN NAMES")
    print("=" * 50)
    
    config = Config()
    sf_connection = SnowflakeConnection(config)
    
    try:
        with sf_connection.get_connection() as conn:
            cursor = conn.cursor()
            
            # Get column information
            print("📋 Fetching column details from Snowflake...")
            cursor.execute("DESCRIBE TABLE RAW.CASH_FLOW")
            columns = cursor.fetchall()
            
            print(f"📊 Found {len(columns)} columns:")
            print("-" * 40)
            
            for i, (name, type_info, nullable, default, *extra) in enumerate(columns, 1):
                print(f"{i:2d}. {name:<35} ({type_info})")
            
            # Also get a sample to see actual column names in SELECT
            print(f"\n🔍 Testing SELECT statement...")
            cursor.execute("SELECT * FROM RAW.CASH_FLOW LIMIT 1")
            
            # Get column names from cursor description
            actual_columns = [desc[0] for desc in cursor.description]
            print(f"📋 Actual SELECT column names ({len(actual_columns)}):")
            print("-" * 40)
            
            for i, col_name in enumerate(actual_columns, 1):
                print(f"{i:2d}. {col_name}")
                
            return actual_columns
            
    except Exception as e:
        print(f"❌ Error: {e}")
        return None

if __name__ == "__main__":
    columns = debug_cash_flow_columns()