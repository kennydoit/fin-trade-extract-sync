#!/usr/bin/env python3
"""
Quick check of earnings call transcript progress after stopping the sync
"""

import psycopg2

def main():
    print("📊 EARNINGS CALL TRANSCRIPT - PROGRESS CHECK")
    print("=" * 60)
    
    try:
        # Connect to PostgreSQL
        conn = psycopg2.connect(
            host="localhost",
            database="fin_trade_extract_sync", 
            user="postgres",
            password="Glaeken01."
        )
        
        cursor = conn.cursor()
        
        # Check if table exists
        cursor.execute("""
            SELECT EXISTS (
                SELECT FROM information_schema.tables 
                WHERE table_schema = 'raw' 
                AND table_name = 'earnings_call_transcript'
            );
        """)
        
        table_exists = cursor.fetchone()[0]
        
        if table_exists:
            # Get current count
            cursor.execute("SELECT COUNT(*) FROM raw.earnings_call_transcript;")
            current_count = cursor.fetchone()[0]
            
            # Get table size
            cursor.execute("""
                SELECT pg_size_pretty(pg_total_relation_size('raw.earnings_call_transcript'));
            """)
            table_size = cursor.fetchone()[0]
            
            print(f"✅ Table exists: raw.earnings_call_transcript")
            print(f"📊 Records synced: {current_count:,}")
            print(f"💾 Table size: {table_size}")
            
            # Calculate progress
            total_source = 6287858  # From checkpoint file
            progress_pct = (current_count / total_source) * 100
            print(f"📈 Progress: {progress_pct:.2f}%")
            
            # Show sample data if any exists
            if current_count > 0:
                print(f"\n📋 Sample data:")
                cursor.execute("SELECT * FROM raw.earnings_call_transcript LIMIT 3;")
                columns = [desc[0] for desc in cursor.description]
                rows = cursor.fetchall()
                
                print(f"Columns: {', '.join(columns)}")
                for i, row in enumerate(rows):
                    print(f"Row {i+1}: {row[:3]}...")  # Show first 3 fields only
            
        else:
            print("❌ Table does not exist")
        
        conn.close()
        
    except Exception as e:
        print(f"❌ Error checking progress: {e}")

if __name__ == "__main__":
    main()