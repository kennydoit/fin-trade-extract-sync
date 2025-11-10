# moved from root
#!/usr/bin/env python3
"""
Sync earnings call transcripts for a subset of symbols from local source database to local target database.
"""

import psycopg2
from psycopg2.extras import execute_batch
import os
from dotenv import load_dotenv

load_dotenv()

# Symbols to sync
test_symbols = [
    'MSFT', 'AAPL', 'GOOG', 'NVDA', 'AMZN', 'META', 'TSLA', 'JPM', 'BRK.B', 'UNH'
]

#test_symbols = ['MSFT']
# SQL for selecting from source
def get_source_select_sql():
    return f"""
        SELECT
            symbol,
            quarter,
            speaker,
            title,
            content,
            sentiment,
            ABS(hashtext(symbol)) % 1000000000 AS symbol_id,
            '2025-10-31'::date AS load_date
        FROM source.earnings_call_transcripts
       -- WHERE symbol IN ({', '.join(['%s'] * len(test_symbols))})
    -- WHERE symbol IN ('MSFT')
    """

def main():
    # Connect to source and target databases
    src_conn = psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", 5432)),
        database="fin_trade_craft",
        user=os.getenv("POSTGRES_USER", "postgres"),
        password=os.getenv("POSTGRES_PASSWORD")
    )
    tgt_conn = psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", 5432)),
        database=os.getenv("POSTGRES_DATABASE", "fin_trade_extract_sync"),
        user=os.getenv("POSTGRES_USER", "postgres"),
        password=os.getenv("POSTGRES_PASSWORD")
    )

    src_cur = src_conn.cursor()
    tgt_cur = tgt_conn.cursor()

    print("Selecting records from source...")
    src_cur.execute(get_source_select_sql())
    rows = src_cur.fetchall()
    total = len(rows)
    print(f"Fetched {total:,} records from source.")

    print("Inserting into target table in batches...")
    insert_sql = """
        INSERT INTO raw.earnings_call_transcripts (
            symbol, quarter, speaker, title, content, sentiment, symbol_id, load_date
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT DO NOTHING
    """
    batch_size = 10000
    inserted = 0
    for i in range(0, total, batch_size):
        batch = rows[i:i+batch_size]
        execute_batch(tgt_cur, insert_sql, batch, page_size=1000)
        tgt_conn.commit()
        inserted += len(batch)
        print(f"Inserted {inserted:,} / {total:,} records...")
    print(f"All {inserted:,} records inserted into target.")
    tgt_conn.commit()
    print(f"Inserted {tgt_cur.rowcount:,} records into target.")
    src_cur.close()
    tgt_cur.close()
    src_conn.close()
    tgt_conn.close()
    print("Sync complete.")

if __name__ == "__main__":
    main()
