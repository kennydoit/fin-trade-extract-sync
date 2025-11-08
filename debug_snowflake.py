#!/usr/bin/env python3
"""
Debug script for Snowflake key pair authentication.
This script helps diagnose connection issues with key pair auth.
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

import os
from dotenv import load_dotenv
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.primitives.asymmetric import rsa
import base64
import snowflake.connector

# Load environment variables
load_dotenv()

def debug_private_key():
    """Debug private key loading and format."""
    key_path = os.getenv('SNOWFLAKE_PRIVATE_KEY_PATH', 'snowflake_rsa_key.der.b64')
    
    print(f"🔍 Debugging private key: {key_path}")
    
    if not Path(key_path).exists():
        print(f"❌ Key file not found: {key_path}")
        return None
    
    try:
        with open(key_path, 'rb') as f:
            key_data = f.read()
        
        print(f"📄 Raw key size: {len(key_data)} bytes")
        
        # Handle base64 encoded keys
        if key_path.endswith('.b64'):
            print("🔄 Decoding base64...")
            key_data = base64.b64decode(key_data)
            print(f"📄 Decoded key size: {len(key_data)} bytes")
        
        # Try to load the private key
        try:
            private_key = serialization.load_der_private_key(key_data, password=None)
            print("✅ Successfully loaded DER private key")
        except ValueError:
            try:
                private_key = serialization.load_pem_private_key(key_data, password=None)
                print("✅ Successfully loaded PEM private key")
            except ValueError as e:
                print(f"❌ Failed to load private key: {e}")
                return None
        
        # Check key properties
        if isinstance(private_key, rsa.RSAPrivateKey):
            print(f"🔑 RSA key size: {private_key.key_size} bits")
        
        # Get public key for verification
        public_key = private_key.public_key()
        public_key_der = public_key.public_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        )
        public_key_b64 = base64.b64encode(public_key_der).decode('ascii')
        
        print(f"🔓 Public key (for Snowflake user setup):")
        print(f"   {public_key_b64}")
        
        return private_key
        
    except Exception as e:
        print(f"❌ Error processing key: {e}")
        return None

def test_snowflake_connection():
    """Test Snowflake connection with key pair."""
    print("\n🔌 Testing Snowflake connection...")
    
    # Load configuration
    account = os.getenv('SNOWFLAKE_ACCOUNT')
    user = os.getenv('SNOWFLAKE_USER')
    database = os.getenv('SNOWFLAKE_DATABASE')
    warehouse = os.getenv('SNOWFLAKE_WAREHOUSE')
    
    print(f"Account: {account}")
    print(f"User: {user}")
    print(f"Database: {database}")
    print(f"Warehouse: {warehouse}")
    
    # Load private key
    private_key = debug_private_key()
    if not private_key:
        return False
    
    try:
        # Convert to format needed by Snowflake connector
        pkb = private_key.private_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        )
        
        print("\n🚀 Attempting connection...")
        conn = snowflake.connector.connect(
            account=account,
            user=user,
            private_key=pkb,
            database=database,
            warehouse=warehouse,
            autocommit=True
        )
        
        # Test query
        cursor = conn.cursor()
        cursor.execute("SELECT CURRENT_USER(), CURRENT_ROLE(), CURRENT_DATABASE()")
        result = cursor.fetchone()
        
        print("✅ Connection successful!")
        print(f"   Current user: {result[0]}")
        print(f"   Current role: {result[1]}")
        print(f"   Current database: {result[2]}")
        
        cursor.close()
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Connection failed: {e}")
        
        # Check for common issues
        if "JWT token is invalid" in str(e):
            print("\n💡 JWT token invalid - Common causes:")
            print("   1. Public key not registered with Snowflake user")
            print("   2. Key format mismatch")
            print("   3. User not configured for key pair auth")
            print("\n🔧 To fix:")
            print("   1. In Snowflake, run: ALTER USER <username> SET RSA_PUBLIC_KEY='<public_key>';")
            print("   2. Ensure the user has proper permissions")
        
        return False

def main():
    """Main debug function."""
    print("🔍 Snowflake Key Pair Authentication Debugger")
    print("=" * 50)
    
    # Check environment
    required_vars = ['SNOWFLAKE_ACCOUNT', 'SNOWFLAKE_USER', 'SNOWFLAKE_DATABASE']
    missing = [var for var in required_vars if not os.getenv(var)]
    
    if missing:
        print(f"❌ Missing environment variables: {missing}")
        return
    
    # Debug key and test connection
    success = test_snowflake_connection()
    
    if success:
        print("\n🎉 All checks passed! Your key pair authentication is working.")
    else:
        print("\n❌ Connection failed. Check the output above for details.")

if __name__ == "__main__":
    main()