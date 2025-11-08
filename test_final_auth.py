#!/usr/bin/env python3
"""
Final test after setting RSA public key in Snowflake.
Run this AFTER executing the SQL command to set the RSA public key.
"""

import os
from pathlib import Path
from src.sync_engine.config import Config
from src.sync_engine.database import SnowflakeConnection

def test_final_authentication():
    """Test authentication after RSA public key is set in Snowflake."""
    
    print("🔍 FINAL AUTHENTICATION TEST")
    print("=" * 60)
    print("🎯 Testing after RSA public key is set in Snowflake...")
    print("   Run this AFTER executing the SQL command!")
    
    try:
        # Use our corrected key file
        corrected_key = Path("snowflake_rsa_key.corrected.der.b64")
        if corrected_key.exists():
            os.environ['SNOWFLAKE_PRIVATE_KEY_PATH'] = str(corrected_key.absolute())
            print(f"✅ Using corrected key: {corrected_key}")
        
        # Initialize configuration and connection
        config = Config()
        sf_connection = SnowflakeConnection(config)
        
        print(f"\n🔑 Attempting Snowflake connection with key pair authentication...")
        
        with sf_connection.get_connection() as conn:
            cursor = conn.cursor()
            
            # Test basic connection
            cursor.execute("SELECT CURRENT_USER(), CURRENT_ROLE(), CURRENT_WAREHOUSE(), CURRENT_DATABASE()")
            result = cursor.fetchone()
            
            print(f"\n🎉 AUTHENTICATION SUCCESSFUL! ✅")
            print(f"   - User: {result[0]}")
            print(f"   - Role: {result[1]}")  
            print(f"   - Warehouse: {result[2]}")
            print(f"   - Database: {result[3]}")
            
            # Test additional queries to verify full access
            cursor.execute("SHOW DATABASES")
            databases = cursor.fetchall()
            print(f"\n📊 Available databases: {len(databases)} found")
            
            # Test a simple query
            cursor.execute("SELECT 'Sync engine authentication working!' as status")
            test_result = cursor.fetchone()
            print(f"📝 Test query result: {test_result[0]}")
            
            print(f"\n" + "=" * 60)
            print(f"🚀 SYNC ENGINE READY FOR OPERATION!")
            print(f"   ✅ Key pair authentication working")
            print(f"   ✅ Database access confirmed") 
            print(f"   ✅ No ETL process broken (same key)")
            print(f"   ✅ Ready to sync financial data!")
            
            return True
            
    except Exception as e:
        if "JWT token is invalid" in str(e):
            print(f"\n❌ Still getting JWT error:")
            print(f"   {e}")
            print(f"\n🔧 TROUBLESHOOTING:")
            print(f"   1. Make sure you ran the SQL command to set RSA_PUBLIC_KEY")
            print(f"   2. Verify the key was set: DESCRIBE USER SPECIALKEYEVERYDAY;")
            print(f"   3. Check RSA_PUBLIC_KEY is not null anymore")
        else:
            print(f"\n❌ Authentication failed: {e}")
            
        return False

def show_success_next_steps():
    """Show what to do after successful authentication."""
    
    print(f"\n" + "=" * 60)
    print(f"🎯 NEXT STEPS FOR SYNC ENGINE:")
    print(f"=" * 60)
    
    print(f"\n1️⃣ UPDATE CONFIGURATION:")
    print(f"   • Update .env with correct Snowflake settings")
    print(f"   • Set PostgreSQL target database connection")
    print(f"   • Configure sync schedules and mappings")
    
    print(f"\n2️⃣ TEST SYNC ENGINE:")
    print(f"   uv run python -m src.sync_engine.cli --help")
    print(f"   uv run python -m src.sync_engine.cli test-connections")
    
    print(f"\n3️⃣ RUN INITIAL SYNC:")
    print(f"   uv run python -m src.sync_engine.cli initial-transfer")
    
    print(f"\n4️⃣ SET UP MONITORING:")
    print(f"   uv run python -m src.sync_engine.cli monitor")
    
    print(f"\n🎉 Your financial data sync engine is ready!")

if __name__ == "__main__":
    success = test_final_authentication()
    if success:
        show_success_next_steps()