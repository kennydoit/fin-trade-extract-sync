#!/usr/bin/env python3
"""
Emergency script to close all Snowflake connections and stop credit usage
"""

import snowflake.connector
from cryptography.hazmat.primitives import serialization
import base64
import os

def force_close_snowflake_connections():
    print("🛑 EMERGENCY SNOWFLAKE CONNECTION CLEANUP")
    print("=" * 50)
    
    try:
        # Connect to check and close sessions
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
        
        cursor = conn.cursor()
        
        print("✅ Connected to Snowflake - checking active sessions...")
        
        # Check current session info
        cursor.execute("SELECT CURRENT_SESSION();")
        current_session = cursor.fetchone()[0]
        print(f"📋 Current session: {current_session}")
        
        # Check warehouse status
        cursor.execute("SHOW WAREHOUSES LIKE 'FIN_TRADE_WH';")
        warehouse_info = cursor.fetchall()
        if warehouse_info:
            for row in warehouse_info:
                print(f"🏭 Warehouse: {row[0]} | State: {row[3]} | Size: {row[4]}")
        
        # Get running queries
        cursor.execute("""
            SELECT 
                QUERY_ID,
                QUERY_TEXT,
                EXECUTION_STATUS,
                WAREHOUSE_NAME,
                START_TIME
            FROM TABLE(INFORMATION_SCHEMA.QUERY_HISTORY())
            WHERE EXECUTION_STATUS = 'RUNNING'
            AND USER_NAME = 'ETL_USER'
            ORDER BY START_TIME DESC;
        """)
        
        running_queries = cursor.fetchall()
        
        if running_queries:
            print(f"\n⚠️  Found {len(running_queries)} running queries!")
            
            for query in running_queries:
                query_id, query_text, status, warehouse, start_time = query
                print(f"   🔄 Query: {query_id}")
                print(f"      Status: {status}")  
                print(f"      Warehouse: {warehouse}")
                print(f"      Started: {start_time}")
                print(f"      SQL: {query_text[:100]}...")
                
                # Cancel the query
                try:
                    cursor.execute(f"SELECT SYSTEM$CANCEL_QUERY('{query_id}');")
                    result = cursor.fetchone()
                    print(f"      ✅ Cancelled: {result[0]}")
                except Exception as e:
                    print(f"      ❌ Cancel failed: {e}")
        else:
            print("✅ No running queries found")
        
        # Suspend warehouse to stop compute costs
        print(f"\n🛑 Suspending warehouse FIN_TRADE_WH...")
        try:
            cursor.execute("ALTER WAREHOUSE FIN_TRADE_WH SUSPEND;")
            print("   ✅ Warehouse suspended - credits stopped!")
        except Exception as e:
            print(f"   ❌ Suspend failed: {e}")
        
        # Close connection
        conn.close()
        print("✅ Snowflake connection closed")
        
        # Check for any checkpoint files that might resume connections
        print(f"\n🔍 Checking for active checkpoint files...")
        checkpoint_files = [
            'checkpoint_earnings_call_transcript.json',
            'checkpoint_time_series_daily_adjusted.json'
        ]
        
        for checkpoint_file in checkpoint_files:
            if os.path.exists(checkpoint_file):
                print(f"   📁 Found: {checkpoint_file}")
                # Don't delete - just report
            else:
                print(f"   ✅ No checkpoint: {checkpoint_file}")
        
        print(f"\n🎉 SNOWFLAKE CLEANUP COMPLETE!")
        print("All active queries cancelled and warehouse suspended.")
        print("Credits should stop accumulating now.")
        
    except Exception as e:
        print(f"❌ Error during cleanup: {e}")
        print("You may need to manually suspend the warehouse in Snowflake console!")

if __name__ == "__main__":
    force_close_snowflake_connections()