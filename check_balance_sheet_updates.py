#!/usr/bin/env python3
"""Check if balance_sheet has new data in Snowflake"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from src.sync_engine.config import Config
from src.sync_engine.database import SnowflakeConnection, PostgreSQLConnection

config = Config()
sf = SnowflakeConnection(config)
pg = PostgreSQLConnection(config)

print("Checking balance_sheet updates...")
print("-" * 60)

# Get a sample symbol
with pg.get_connection() as conn:
    cur = conn.cursor()
    cur.execute("""
        SELECT symbol, delta_start_date 
        FROM raw.pg_etl_watermarks 
        WHERE table_name = 'BALANCE_SHEET' 
        AND update_eligible = 'FORWARD UPDATE'
        LIMIT 3
    """)
    symbols = cur.fetchall()

# Check Snowflake for new data
with sf.get_connection() as conn:
    cur = conn.cursor()
    
    for symbol, delta_start in symbols:
        cur.execute("""
            SELECT COUNT(*), MAX(FISCAL_DATE_ENDING), MAX(LOAD_DATE)
            FROM RAW.BALANCE_SHEET 
            WHERE SYMBOL = %s AND FISCAL_DATE_ENDING >= %s
        """, (symbol, delta_start))
        
        count, max_fiscal, max_load = cur.fetchone()
        print(f"{symbol}:")
        print(f"  Delta start: {delta_start}")
        print(f"  New records in Snowflake: {count}")
        print(f"  Max fiscal_date_ending: {max_fiscal}")
        print(f"  Max load_date: {max_load}")
        print()

# Check Postgres
print("\nPostgres balance_sheet status:")
with pg.get_connection() as conn:
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*), MAX(load_date) FROM raw.balance_sheet")
    count, max_load = cur.fetchone()
    print(f"  Total rows: {count:,}")
    print(f"  Max load_date: {max_load}")
