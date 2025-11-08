#!/usr/bin/env python3
"""Check all tables in PostgreSQL to see what was actually created"""

from src.sync_engine.config import Config
from src.sync_engine.database import PostgreSQLConnection

def main():
    config = Config()
    pg = PostgreSQLConnection(config)
    
    # Check all tables in public schema
    with pg.get_connection() as conn:
        cursor = conn.cursor()
        
        # Get all tables
        cursor.execute("""
            SELECT table_name, 
                   pg_size_pretty(pg_total_relation_size(quote_ident(table_name))) as size
            FROM information_schema.tables 
            WHERE table_schema = 'public'
            AND table_type = 'BASE TABLE'
            ORDER BY pg_total_relation_size(quote_ident(table_name)) DESC
        """)
        
        tables = cursor.fetchall()
        
        print("📋 ALL TABLES IN POSTGRESQL PUBLIC SCHEMA:")
        print("=" * 60)
        
        if not tables:
            print("   ❌ No tables found in public schema")
        else:
            for table_name, size in tables:
                cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
                count = cursor.fetchone()[0]
                print(f"   📊 {table_name:30} | {count:>10,} records | {size}")
        
        # Also check if tables exist in other schemas
        cursor.execute("""
            SELECT table_schema, table_name, 
                   pg_size_pretty(pg_total_relation_size(quote_ident(table_schema)||'.'||quote_ident(table_name))) as size
            FROM information_schema.tables 
            WHERE table_name IN ('fred_commodities', 'etf_profile', 'etl_watermarks', 'company_overview', 'economic_indicators', 'insider_transactions')
            AND table_type = 'BASE TABLE'
            ORDER BY table_schema, table_name
        """)
        
        schema_tables = cursor.fetchall()
        
        if schema_tables:
            print("\n📋 MEDIUM TABLES FOUND IN ANY SCHEMA:")
            print("=" * 60)
            for schema, table_name, size in schema_tables:
                cursor.execute(f"SELECT COUNT(*) FROM {schema}.{table_name}")
                count = cursor.fetchone()[0]
                print(f"   📊 {schema}.{table_name:25} | {count:>10,} records | {size}")

if __name__ == "__main__":
    main()