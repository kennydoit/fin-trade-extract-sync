import multiprocessing
import snowflake.connector
import psycopg2
import csv, tempfile, os
from dotenv import load_dotenv
import time

load_dotenv()

def get_snowflake_connection():
    import base64
    from cryptography.hazmat.primitives import serialization
    key_file_path = 'snowflake_rsa_key.corrected.der.b64'
    with open(key_file_path, 'r', encoding='utf-8-sig') as f:
        key_content = f.read().strip()
    key_data = base64.b64decode(key_content)
    private_key = serialization.load_der_private_key(key_data, password=None)
    pkb = private_key.private_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption()
    )
    conn = snowflake.connector.connect(
        account='GIDLNKY-MBC80835',
        user='ETL_USER',
        database='FIN_TRADE_EXTRACT',
        schema='RAW',
        warehouse='FIN_TRADE_WH',
        private_key=pkb,
        autocommit=True
    )
    return conn

def get_postgres_connection():
    return psycopg2.connect(
        host=os.getenv('POSTGRES_HOST', 'localhost'),
        port=int(os.getenv('POSTGRES_PORT', 5432)),
        database=os.getenv('POSTGRES_DATABASE', 'fin_trade_extract_sync'),
        user=os.getenv('POSTGRES_USER', 'postgres'),
        password=os.getenv('POSTGRES_PASSWORD')
    )

def sync_part_table_worker(part_index, batch_size):
    start_id = (part_index - 1) * 25
    end_id = part_index * 25 - 1
    part_table = f"raw.earnings_call_transcripts_part_{part_index}"
    sf_conn = get_snowflake_connection()
    sf_cursor = sf_conn.cursor()
    pg_conn = get_postgres_connection()
    pg_cursor = pg_conn.cursor()
    pg_cursor.execute("SET maintenance_work_mem = '2097151kB';")
    pg_cursor.execute("SET work_mem = '512MB';")
    pg_cursor.execute("SET temp_buffers = '2GB';")
    create_part_sql = f"""
    CREATE UNLOGGED TABLE IF NOT EXISTS {part_table} (
        symbol VARCHAR(20) NOT NULL,
        quarter VARCHAR(10),
        speaker TEXT,
        title TEXT,
        content TEXT,
        sentiment VARCHAR(20),
        symbol_id BIGINT,
        load_date DATE
    );
    """
    pg_cursor.execute(create_part_sql)
    pg_conn.commit()
    offset = 0
    while True:
        select_query = f"""
        SELECT symbol, quarter, speaker, title, content, sentiment, symbol_id, load_date
        FROM RAW.EARNINGS_CALL_TRANSCRIPT
        WHERE CAST(RIGHT(symbol_id::TEXT, 3) AS INTEGER) BETWEEN {start_id} AND {end_id}
        ORDER BY symbol, quarter, speaker
        LIMIT {batch_size} OFFSET {offset}
        """
        sf_cursor.execute(select_query)
        rows = sf_cursor.fetchall()
        if not rows:
            break
        temp_csv = tempfile.NamedTemporaryFile(delete=False, mode='w', newline='', suffix='.csv', encoding='utf-8')
        writer = csv.writer(temp_csv)
        for row in rows:
            writer.writerow(row)
        temp_csv.close()
        with open(temp_csv.name, 'r', encoding='utf-8') as f:
            pg_cursor.copy_expert(
                f"COPY {part_table} (symbol, quarter, speaker, title, content, sentiment, symbol_id, load_date) FROM STDIN WITH CSV", f)
        pg_conn.commit()
        os.unlink(temp_csv.name)
        offset += batch_size
    sf_cursor.close()
    sf_conn.close()
    pg_cursor.close()
    pg_conn.close()
    print(f"✅ Finished loading {part_table}")

if __name__ == "__main__":
    batch_size = 50000
    print("🚀 Starting parallel sync for 40 part tables (earnings call transcripts)...")
    with multiprocessing.Pool(processes=8) as pool:
        pool.starmap(sync_part_table_worker, [(i, batch_size) for i in range(1, 41)])
    print("✅ All part tables loaded in parallel.")
