#!/usr/bin/env python3
"""
Explore RAW.BALANCE_SHEET table structure and create a targeted sync.
Starting small with just this one table.
"""

import os
from pathlib import Path
from src.sync_engine.config import Config
from src.sync_engine.database import SnowflakeConnection

def explore_balance_sheet_table():
    """Explore the RAW.BALANCE_SHEET table structure and data."""
    
    print("🔍 EXPLORING RAW.BALANCE_SHEET TABLE")
    print("=" * 60)
    
    try:
        # Setup connection
        config = Config()
        sf_connection = SnowflakeConnection(config)
        
        with sf_connection.get_connection() as conn:
            cursor = conn.cursor()
            
            print("📊 1. TABLE STRUCTURE:")
            print("-" * 30)
            cursor.execute("DESCRIBE TABLE RAW.BALANCE_SHEET")
            columns = cursor.fetchall()
            
            for col in columns:
                # Handle variable number of columns returned by DESCRIBE
                col_name = col[0] 
                col_type = col[1]
                nullable = col[2] if len(col) > 2 else 'Y'
                print(f"   {col_name:<25} {col_type:<20} {'NULL' if nullable == 'Y' else 'NOT NULL'}")
            
            print(f"\n📈 2. TABLE STATISTICS:")
            print("-" * 30)
            cursor.execute("SELECT COUNT(*) as row_count FROM RAW.BALANCE_SHEET")
            row_count = cursor.fetchone()[0]
            print(f"   Total rows: {row_count:,}")
            
            if row_count > 0:
                print(f"\n📋 3. SAMPLE DATA (first 5 rows):")
                print("-" * 30)
                cursor.execute("SELECT * FROM RAW.BALANCE_SHEET LIMIT 5")
                sample_data = cursor.fetchall()
                
                # Get column names for headers
                col_names = [desc[0] for desc in cursor.description]
                
                # Print headers
                header = " | ".join(f"{name:<15}" for name in col_names[:6])  # First 6 columns
                print(f"   {header}")
                print(f"   {'-' * len(header)}")
                
                # Print sample data
                for row in sample_data:
                    row_str = " | ".join(f"{str(val):<15}" for val in row[:6])  # First 6 columns
                    print(f"   {row_str}")
                
                print(f"\n🔍 4. DATA ANALYSIS:")
                print("-" * 30)
                
                # Check for date columns to understand data recency
                date_columns = []
                for col in columns:
                    col_name, col_type = col[0], col[1]
                    if 'DATE' in col_type.upper() or 'TIMESTAMP' in col_type.upper():
                        date_columns.append(col_name)
                
                if date_columns:
                    print(f"   Date columns found: {', '.join(date_columns)}")
                    for date_col in date_columns[:2]:  # Check first 2 date columns
                        cursor.execute(f"SELECT MIN({date_col}), MAX({date_col}) FROM RAW.BALANCE_SHEET WHERE {date_col} IS NOT NULL")
                        min_date, max_date = cursor.fetchone()
                        if min_date and max_date:
                            print(f"   {date_col}: {min_date} to {max_date}")
                
                # Check for potential primary key columns
                print(f"\n🔑 5. POTENTIAL KEY COLUMNS:")
                print("-" * 30)
                key_candidates = []
                for col in columns:
                    col_name = col[0]
                    if any(keyword in col_name.upper() for keyword in ['ID', 'KEY', 'CODE', 'SYMBOL']):
                        key_candidates.append(col_name)
                
                if key_candidates:
                    for key_col in key_candidates[:3]:  # Check first 3 candidates
                        cursor.execute(f"SELECT COUNT(DISTINCT {key_col}) as unique_count FROM RAW.BALANCE_SHEET")
                        unique_count = cursor.fetchone()[0]
                        uniqueness = (unique_count / row_count) * 100 if row_count > 0 else 0
                        print(f"   {key_col}: {unique_count:,} unique ({uniqueness:.1f}% unique)")
            
            return columns, row_count
            
    except Exception as e:
        print(f"❌ Error exploring table: {e}")
        return None, 0

def create_balance_sheet_sync_config(columns):
    """Create a focused sync configuration for RAW.BALANCE_SHEET."""
    
    print(f"\n🛠️  CREATING BALANCE_SHEET SYNC CONFIGURATION")
    print("=" * 60)
    
    if not columns:
        print("❌ No column information available")
        return
    
    # Generate PostgreSQL DDL for the table
    postgres_ddl = generate_postgres_ddl_for_balance_sheet(columns)
    
    # Create a simple sync config
    sync_config = {
        "source": {
            "type": "snowflake",
            "database": "FIN_TRADE_EXTRACT",
            "schema": "RAW",
            "table": "BALANCE_SHEET"
        },
        "target": {
            "type": "postgresql",
            "database": "fin_trade_extract_sync",
            "schema": "raw",
            "table": "balance_sheet"
        },
        "sync_mode": "full_refresh",  # Start simple
        "columns": [col[0] for col in columns]
    }
    
    # Save configuration
    import json
    config_file = Path("balance_sheet_sync_config.json")
    with open(config_file, 'w') as f:
        json.dump(sync_config, f, indent=2)
    
    print(f"💾 Saved sync configuration: {config_file}")
    
    # Save PostgreSQL DDL
    ddl_file = Path("balance_sheet_postgres_ddl.sql")
    with open(ddl_file, 'w') as f:
        f.write(postgres_ddl)
    
    print(f"💾 Saved PostgreSQL DDL: {ddl_file}")
    
    return sync_config

def generate_postgres_ddl_for_balance_sheet(columns):
    """Generate PostgreSQL DDL for RAW.BALANCE_SHEET table."""
    
    # Snowflake to PostgreSQL type mapping
    type_mapping = {
        'NUMBER': 'NUMERIC',
        'FLOAT': 'DOUBLE PRECISION', 
        'VARCHAR': 'TEXT',
        'STRING': 'TEXT',
        'BOOLEAN': 'BOOLEAN',
        'DATE': 'DATE',
        'TIMESTAMP_NTZ': 'TIMESTAMP',
        'TIMESTAMP_LTZ': 'TIMESTAMP WITH TIME ZONE',
        'TIMESTAMP_TZ': 'TIMESTAMP WITH TIME ZONE'
    }
    
    ddl = "-- PostgreSQL DDL for RAW.BALANCE_SHEET sync\n"
    ddl += "-- Generated automatically\n\n"
    ddl += "CREATE SCHEMA IF NOT EXISTS raw;\n\n"
    ddl += "DROP TABLE IF EXISTS raw.balance_sheet CASCADE;\n\n"
    ddl += "CREATE TABLE raw.balance_sheet (\n"
    
    column_definitions = []
    for col in columns:
        col_name = col[0]
        col_type = col[1]
        nullable = col[2] if len(col) > 2 else 'Y'
        
        # Extract base type
        base_type = col_type.split('(')[0].upper()
        postgres_type = type_mapping.get(base_type, 'TEXT')
        
        # Handle precision for numeric types
        if '(' in col_type and base_type in ['NUMBER', 'VARCHAR']:
            precision = col_type.split('(')[1].split(')')[0]
            if base_type == 'NUMBER':
                postgres_type = f"NUMERIC({precision})"
            elif base_type == 'VARCHAR':
                postgres_type = f"VARCHAR({precision})"
        
        null_constraint = "" if nullable == 'Y' else " NOT NULL"
        column_definitions.append(f"    {col_name.lower()} {postgres_type}{null_constraint}")
    
    ddl += ",\n".join(column_definitions)
    ddl += "\n);\n\n"
    
    # Add indexes for common key columns
    ddl += "-- Add indexes for performance\n"
    key_columns = []
    for col in columns:
        col_name = col[0]
        if any(keyword in col_name.upper() for keyword in ['ID', 'KEY', 'SYMBOL', 'DATE']):
            key_columns.append(col_name.lower())
    
    for key_col in key_columns[:3]:  # Limit to first 3 key columns
        ddl += f"CREATE INDEX IF NOT EXISTS idx_balance_sheet_{key_col} ON raw.balance_sheet({key_col});\n"
    
    return ddl

if __name__ == "__main__":
    columns, row_count = explore_balance_sheet_table()
    if columns and row_count > 0:
        create_balance_sheet_sync_config(columns)
        print(f"\n🎯 READY FOR BALANCE_SHEET SYNC!")
        print(f"   • Table analyzed: {len(columns)} columns, {row_count:,} rows")
        print(f"   • Configuration created")
        print(f"   • PostgreSQL DDL generated")
        print(f"   • Ready to start sync!")
    else:
        print(f"\n❌ Cannot proceed - table exploration failed")