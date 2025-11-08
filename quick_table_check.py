#!/usr/bin/env python3
"""Quick test to verify medium tables exist in PostgreSQL"""

from src.sync_engine.config import Config
from src.sync_engine.database import PostgreSQLConnection

def main():
    config = Config()
    pg = PostgreSQLConnection(config)
    
    # Check what tables exist
    query = """
    SELECT table_name 
    FROM information_schema.tables 
    WHERE table_schema = 'public' 
    AND table_name IN ('fred_commodities', 'etf_profile', 'etl_watermarks', 'company_overview', 'economic_indicators', 'insider_transactions')
    ORDER BY table_name
    """
    
    cursor = pg.execute_query(query)
    tables = [row[0] for row in cursor.fetchall()]
    
    print("📋 Tables found in PostgreSQL:")
    for table in tables:
        count_query = f"SELECT COUNT(*) FROM {table}"
        count_cursor = pg.execute_query(count_query)
        count = count_cursor.fetchone()[0]
        print(f"   ✅ {table}: {count:,} records")
    
    if not tables:
        print("   ❌ No medium tables found in PostgreSQL")

if __name__ == "__main__":
    main()