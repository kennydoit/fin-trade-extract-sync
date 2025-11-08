#!/usr/bin/env python3
"""Test Snowflake authentication with the properly decoded key."""

import os
from pathlib import Path
from src.sync_engine.config import Config
from src.sync_engine.database import SnowflakeConnection

def test_fixed_auth():
    """Test Snowflake authentication with corrected key handling."""
    
    print("🔍 Testing Snowflake authentication with fixed key handling...")
    
    # Use the corrected key file
    corrected_key = Path("snowflake_rsa_key.corrected.der.b64")
    if corrected_key.exists():
        print(f"✅ Using corrected key file: {corrected_key}")
        # Temporarily set the corrected key path
        os.environ['SNOWFLAKE_PRIVATE_KEY_PATH'] = str(corrected_key.absolute())
    else:
        print("ℹ️ Using original key file (with fixed decoding)")
    
    try:
        # Initialize configuration
        config = Config()
        
        # Test Snowflake connection
        sf_manager = SnowflakeConnection(config)
        
        print("🔑 Testing Snowflake connection...")
        with sf_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT CURRENT_USER(), CURRENT_ROLE(), CURRENT_WAREHOUSE()")
            result = cursor.fetchone()
            
            print("✅ Snowflake authentication successful!")
            print(f"   - User: {result[0]}")
            print(f"   - Role: {result[1]}")  
            print(f"   - Warehouse: {result[2]}")
            
            return True
            
    except Exception as e:
        print(f"❌ Authentication failed: {e}")
        return False

if __name__ == "__main__":
    test_fixed_auth()