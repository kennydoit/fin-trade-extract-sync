#!/usr/bin/env python3
"""Generate DDL for earnings_call_transcripts table"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from src.sync_engine.config import Config
from src.sync_engine.database import SnowflakeConnection

config = Config()
sf = SnowflakeConnection(config)

with sf.get_connection() as conn:
    cur = conn.cursor()
    cur.execute('DESCRIBE TABLE RAW.EARNINGS_CALL_TRANSCRIPT')
    cols = cur.fetchall()
    
    print('CREATE TABLE raw.earnings_call_transcripts (')
    for i, col in enumerate(cols):
        name = col[0].lower()
        dtype = col[1]
        nullable = 'NULL' if col[3] == 'Y' else 'NOT NULL'
        
        # Map Snowflake types to PostgreSQL
        if 'VARCHAR' in dtype or 'TEXT' in dtype:
            pg_type = 'TEXT'
        elif 'NUMBER' in dtype or 'NUMERIC' in dtype or 'DECIMAL' in dtype:
            pg_type = 'NUMERIC'
        elif 'TIMESTAMP' in dtype:
            pg_type = 'TIMESTAMP'
        elif 'DATE' in dtype:
            pg_type = 'VARCHAR(10)'  # For YYYYQQ format
        elif 'BOOLEAN' in dtype:
            pg_type = 'BOOLEAN'
        else:
            pg_type = dtype
        
        comma = ',' if i < len(cols) - 1 else ''
        print(f'    {name} {pg_type}{comma}')
    
    print(');')
    cur.close()
