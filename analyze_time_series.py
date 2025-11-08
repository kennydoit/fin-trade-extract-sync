#!/usr/bin/env python3
"""
Quick analysis of time_series_daily_adjusted to understand the scale and cost implications
"""

import snowflake.connector
import psycopg2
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

def analyze_time_series():
    print("📊 TIME SERIES DAILY ADJUSTED - SCALE ANALYSIS")
    print("=" * 70)
    
    sf_conn = get_snowflake_connection()
    cursor = sf_conn.cursor()
    
    try:
        # Basic table info
        cursor.execute("DESCRIBE TABLE RAW.TIME_SERIES_DAILY_ADJUSTED;")
        columns = cursor.fetchall()
        print(f"📋 Columns ({len(columns)}): {', '.join([col[0] for col in columns[:8]])}{'...' if len(columns) > 8 else ''}")
        
        # Total count 
        cursor.execute("SELECT COUNT(*) FROM RAW.TIME_SERIES_DAILY_ADJUSTED;")
        total_count = cursor.fetchone()[0]
        print(f"📊 Total records: {total_count:,}")
        
        # Date range analysis
        cursor.execute("""
            SELECT 
                MIN(DATE) as earliest_date,
                MAX(DATE) as latest_date,
                COUNT(DISTINCT SYMBOL) as unique_symbols
            FROM RAW.TIME_SERIES_DAILY_ADJUSTED;
        """)
        date_info = cursor.fetchone()
        print(f"📅 Date range: {date_info[0]} to {date_info[1]}")
        print(f"📈 Unique symbols: {date_info[2]:,}")
        
        # Recent data analysis (cost-effective option)
        cursor.execute("""
            SELECT COUNT(*) 
            FROM RAW.TIME_SERIES_DAILY_ADJUSTED 
            WHERE DATE >= '2023-01-01';
        """)
        recent_count = cursor.fetchone()[0]
        recent_pct = (recent_count / total_count) * 100
        print(f"📊 Records since 2023: {recent_count:,} ({recent_pct:.1f}% of total)")
        
        # Popular symbols analysis
        cursor.execute("""
            SELECT SYMBOL, COUNT(*) as record_count
            FROM RAW.TIME_SERIES_DAILY_ADJUSTED 
            GROUP BY SYMBOL 
            ORDER BY record_count DESC 
            LIMIT 10;
        """)
        top_symbols = cursor.fetchall()
        print(f"\n📈 Top 10 symbols by record count:")
        for symbol, count in top_symbols:
            print(f"   {symbol}: {count:,} records")
        
        # Sample row size estimation
        cursor.execute("""
            SELECT 
                LENGTH(OBJECT_CONSTRUCT(*)) as row_size_bytes
            FROM RAW.TIME_SERIES_DAILY_ADJUSTED
            LIMIT 100;
        """)
        sample_sizes = cursor.fetchall()
        avg_row_size = sum([row[0] for row in sample_sizes]) / len(sample_sizes)
        estimated_gb = (total_count * avg_row_size) / (1024**3)
        
        print(f"\n💾 Size estimates:")
        print(f"   Avg row size: {avg_row_size:.0f} bytes")
        print(f"   Total estimated size: {estimated_gb:.1f} GB")
        
        # Time/cost estimates
        records_per_hour = 80 * 3600  # Based on earnings call performance
        total_hours = total_count / records_per_hour
        recent_hours = recent_count / records_per_hour
        
        print(f"\n⏱️  Sync time estimates (at 80 rec/sec):")
        print(f"   Full dataset: {total_hours:.1f} hours ({total_hours/24:.1f} days)")
        print(f"   Recent data (2023+): {recent_hours:.1f} hours")
        
        print(f"\n💰 COST WARNING:")
        print(f"   Full sync would require {total_hours:.0f} hours of Snowflake compute!")
        print(f"   This could cost hundreds of dollars in credits.")
        
        # Recommendations
        print(f"\n🎯 COST-EFFECTIVE OPTIONS:")
        print(f"   1. Recent data only (2023+): {recent_count:,} records ({recent_hours:.1f}h)")
        print(f"   2. Top 100 symbols only: ~{(recent_count/date_info[2])*100:,.0f} records")
        print(f"   3. Sample subset: 1M records (~12 hours)")
        print(f"   4. Specific date range (e.g., 2024 only)")
        
    except Exception as e:
        print(f"❌ Analysis failed: {e}")
    
    finally:
        sf_conn.close()

if __name__ == "__main__":
    analyze_time_series()