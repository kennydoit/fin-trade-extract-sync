#!/usr/bin/env python3
"""
Cost-effective time series sync options - selective data extraction
"""

import time
import json
import snowflake.connector
import psycopg2
import os
from pathlib import Path
from cryptography.hazmat.primitives import serialization
import base64

def get_snowflake_connection():
    """Create Snowflake connection using RSA key authentication"""
    try:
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
        
    except Exception as e:
        print(f"Failed to connect to Snowflake: {e}")
        raise

def get_postgres_connection():
    """Create PostgreSQL connection"""
    try:
        conn = psycopg2.connect(
            host="localhost",
            database="fin_trade_extract_sync", 
            user="postgres",
            password="Glaeken01."
        )
        return conn
    except Exception as e:
        print(f"Failed to connect to PostgreSQL: {e}")
        raise

class SelectiveTimeSeriesSyncer:
    """Cost-effective time series syncer with filtering options"""
    
    def __init__(self, option_name, where_clause=""):
        self.option_name = option_name
        self.where_clause = where_clause
        self.table_name = f"time_series_{option_name}"
        self.sf_conn = get_snowflake_connection()
        self.pg_conn = get_postgres_connection()
        self.sf_cursor = self.sf_conn.cursor()
        self.pg_cursor = self.pg_conn.cursor()
    
    def create_postgres_table(self):
        """Create optimized PostgreSQL table for time series data"""
        print(f"🔧 Creating table: {self.table_name}")
        
        # Drop existing table
        drop_sql = f"DROP TABLE IF EXISTS raw.{self.table_name} CASCADE;"
        self.pg_cursor.execute(drop_sql)
        self.pg_conn.commit()
        
        # Create optimized table structure
        create_sql = f"""
        CREATE TABLE raw.{self.table_name} (
            symbol_id TEXT,
            symbol VARCHAR(20),
            date DATE,
            open NUMERIC,
            high NUMERIC,
            low NUMERIC,
            close NUMERIC,
            adjusted_close NUMERIC,
            volume BIGINT,
            dividend_amount NUMERIC,
            split_coefficient NUMERIC,
            load_date TIMESTAMP
        );
        """
        
        self.pg_cursor.execute(create_sql)
        self.pg_conn.commit()
        
        # Create performance index
        index_sql = f"CREATE INDEX idx_{self.table_name}_symbol_date ON raw.{self.table_name} (symbol, date);"
        self.pg_cursor.execute(index_sql)
        self.pg_conn.commit()
        
        print(f"   ✅ Table and index created")
    
    def sync_selective_data(self):
        """Sync filtered time series data efficiently"""
        
        # Get count for this selection
        count_query = f"SELECT COUNT(*) FROM RAW.TIME_SERIES_DAILY_ADJUSTED"
        if self.where_clause:
            count_query += f" WHERE {self.where_clause}"
        
        self.sf_cursor.execute(count_query)
        total_count = self.sf_cursor.fetchone()[0]
        
        print(f"📊 Selected records: {total_count:,}")
        
        if total_count == 0:
            print("⚠️  No records match the criteria")
            return 0, 0
        
        # Estimate time
        estimated_hours = total_count / (2000 * 3600)  # 2000 rec/sec for numeric data
        print(f"⏱️  Estimated time: {estimated_hours:.1f} hours")
        
        if estimated_hours > 2:
            print(f"⚠️  This will still take {estimated_hours:.1f} hours and consume significant credits!")
            response = input("Continue? (y/n): ").lower()
            if response != 'y':
                print("Sync cancelled.")
                return 0, 0
        
        # Create table
        self.create_postgres_table()
        
        # Sync with optimized batches
        batch_size = 2000  # Larger batches for numeric data
        processed = 0
        
        start_time = time.time()
        
        while processed < total_count:
            print(f"🔄 Processing batch {processed:,} - {min(processed + batch_size, total_count):,}")
            
            # Build query with filtering
            select_query = f"""
            SELECT * FROM RAW.TIME_SERIES_DAILY_ADJUSTED
            """
            if self.where_clause:
                select_query += f" WHERE {self.where_clause}"
            
            select_query += f"""
            ORDER BY SYMBOL, DATE
            LIMIT {batch_size} OFFSET {processed}
            """
            
            self.sf_cursor.execute(select_query)
            rows = self.sf_cursor.fetchall()
            
            if not rows:
                break
            
            # Insert batch
            insert_query = f"""
            INSERT INTO raw.{self.table_name} 
            (symbol_id, symbol, date, open, high, low, close, adjusted_close, 
             volume, dividend_amount, split_coefficient, load_date)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
            
            try:
                self.pg_cursor.executemany(insert_query, rows)
                self.pg_conn.commit()
                
                batch_count = len(rows)
                processed += batch_count
                
                # Progress metrics
                elapsed = time.time() - start_time
                if elapsed > 0:
                    records_per_sec = processed / elapsed
                    progress_pct = (processed / total_count) * 100
                    eta_seconds = (total_count - processed) / records_per_sec if records_per_sec > 0 else 0
                    eta_formatted = f"{int(eta_seconds//3600)}h {int((eta_seconds%3600)//60)}m"
                    
                    print(f"      ✅ {batch_count} rows | {records_per_sec:.0f} rec/sec | Progress: {progress_pct:.1f}% | ETA: {eta_formatted}")
                
            except Exception as e:
                print(f"      ❌ Batch failed: {e}")
                break
        
        # Final verification
        final_count_query = f"SELECT COUNT(*) FROM raw.{self.table_name};"
        self.pg_cursor.execute(final_count_query)
        final_count = self.pg_cursor.fetchone()[0]
        
        success_rate = (final_count / total_count) * 100 if total_count > 0 else 0
        
        print(f"\n✅ Sync completed for {self.option_name}")
        print(f"   Source: {total_count:,} records")
        print(f"   Target: {final_count:,} records")
        print(f"   Success rate: {success_rate:.1f}%")
        
        return final_count, success_rate
    
    def __del__(self):
        """Cleanup connections"""
        try:
            if hasattr(self, 'sf_conn'):
                self.sf_conn.close()
            if hasattr(self, 'pg_conn'):
                self.pg_conn.close()
        except:
            pass

def main():
    print("🎯 COST-EFFECTIVE TIME SERIES SYNC OPTIONS")
    print("=" * 70)
    
    options = {
        "1": {
            "name": "recent_2024",
            "description": "Recent data (2024 only) - ~3M records",
            "where": "DATE >= '2024-01-01'"
        },
        "2": {
            "name": "recent_2023_plus", 
            "description": "Recent data (2023+) - ~7.7M records",
            "where": "DATE >= '2023-01-01'"
        },
        "3": {
            "name": "sample_1m",
            "description": "Representative sample - 1M most recent records",
            "where": "DATE >= (SELECT DATE FROM (SELECT DATE FROM RAW.TIME_SERIES_DAILY_ADJUSTED ORDER BY DATE DESC LIMIT 1000000 OFFSET 0) ORDER BY DATE ASC LIMIT 1)"
        },
        "4": {
            "name": "top_100_symbols",
            "description": "Top 100 symbols (all history) - ~650k records",
            "where": """SYMBOL IN (
                SELECT SYMBOL FROM (
                    SELECT SYMBOL, COUNT(*) as cnt 
                    FROM RAW.TIME_SERIES_DAILY_ADJUSTED 
                    GROUP BY SYMBOL 
                    ORDER BY cnt DESC 
                    LIMIT 100
                )
            )"""
        },
        "5": {
            "name": "sp500_recent",
            "description": "Major stocks (2023+) - Filtered subset",
            "where": "DATE >= '2023-01-01' AND SYMBOL IN ('AAPL','MSFT','GOOGL','AMZN','TSLA','META','NVDA','JPM','JNJ','V','PG','UNH','HD','MA','BAC','ABBV','PFE','KO','AVGO','PEP','TMO','COST','MRK','DHR','VZ','ABT','ADBE','CRM','NFLX','WMT','NKE','MDT','T','CVX','XOM','LLY','QCOM','TXN','NEE','HON','UPS','IBM','LOW','AMGN','SPGI','GS','CAT','BMY','RTX','SBUX','DE','AXP','BLK','AMT','ELV','GILD','MMM','CVS','MDLZ','CI','ZTS','SYK','CB','MO','ISRG','TGT','DUK','CL','EOG','ITW','PNC','AON','CME','USB','WM','EQIX','APD','GE','COP','MMC','ECL','FDX','GM','ATVI','NSC','SHW','MCK','JCI','F','DXCM','ADI','MSI','IFF','A','PSA','EW','PPG','HUM','CTAS','TRV','ROP','FAST','PAYX','ODFL','YUM','CMG','VRSK','EA','TEL','ROST','CTSH','GLW','CARR','ALL','AEP','KLAC','KMB','BKNG','WBA','EBAY','MCHP','XEL','FTV','MPWR')"
        }
    }
    
    print("Available options:")
    for key, option in options.items():
        print(f"   {key}. {option['description']}")
    
    choice = input("\nSelect option (1-5) or 'q' to quit: ").strip()
    
    if choice == 'q':
        print("Cancelled.")
        return
    
    if choice not in options:
        print("Invalid choice.")
        return
    
    selected = options[choice]
    print(f"\n🚀 Starting sync: {selected['description']}")
    
    try:
        syncer = SelectiveTimeSeriesSyncer(selected['name'], selected['where'])
        final_count, success_rate = syncer.sync_selective_data()
        
        if success_rate >= 99:
            print(f"🎉 Successfully synced {selected['description']}!")
        else:
            print(f"⚠️  Partial sync completed: {success_rate:.1f}%")
            
    except Exception as e:
        print(f"❌ Sync failed: {e}")

if __name__ == "__main__":
    main()