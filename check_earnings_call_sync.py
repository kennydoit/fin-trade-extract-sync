#!/usr/bin/env python3
"""Check earnings call transcript sync issue"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from src.sync_engine.config import Config
from src.sync_engine.database import SnowflakeConnection, PostgreSQLConnection

config = Config()
sf = SnowflakeConnection(config)
pg = PostgreSQLConnection(config)

print("Checking earnings_call_transcripts sync issue...")
print("-" * 60)

# Get sample symbols eligible for update
with pg.get_connection() as conn:
    cur = conn.cursor()
    cur.execute("""
        SELECT symbol, delta_start_date 
        FROM raw.pg_etl_watermarks 
        WHERE table_name = 'EARNINGS_CALL_TRANSCRIPTS' 
        AND update_eligible = 'FORWARD UPDATE'
        LIMIT 3
    """)
    symbols = cur.fetchall()
    print(f"Found {len(symbols)} symbols for FORWARD UPDATE\n")

# Check Snowflake data
with sf.get_connection() as conn:
    cur = conn.cursor()
    
    for symbol, delta_start_date in symbols:
        # Convert to quarter format
        year = delta_start_date.year
        month = delta_start_date.month
        quarter = ((month - 1) // 3) + 1
        quarter_str = f"{year}Q{quarter}"
        
        print(f"{symbol}:")
        print(f"  Delta start date: {delta_start_date}")
        print(f"  Quarter string: {quarter_str}")
        
        # Check what's in Snowflake
        cur.execute("""
            SELECT DATE, COUNT(*)
            FROM RAW.EARNINGS_CALL_TRANSCRIPTS
            WHERE SYMBOL = %s
            GROUP BY DATE
            ORDER BY DATE DESC
            LIMIT 5
        """, (symbol,))
        
        sf_dates = cur.fetchall()
        print(f"  Recent dates in Snowflake:")
        for date, count in sf_dates:
            print(f"    {date}: {count} records")
        
        # Test the comparison
        cur.execute("""
            SELECT COUNT(*)
            FROM RAW.EARNINGS_CALL_TRANSCRIPTS
            WHERE SYMBOL = %s AND DATE >= %s
        """, (symbol, quarter_str))
        
        count = cur.fetchone()[0]
        print(f"  Records with DATE >= '{quarter_str}': {count}")
        print()

# Check Postgres
print("\nPostgres earnings_call_transcripts status:")
with pg.get_connection() as conn:
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM raw.earnings_call_transcripts")
    count = cur.fetchone()[0]
    print(f"  Total rows: {count:,}")
