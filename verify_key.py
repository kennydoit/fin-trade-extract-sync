#!/usr/bin/env python3
"""
Verify that the public key in Snowflake matches our private key.
This script helps identify format mismatches.
"""

import sys
from pathlib import Path
import os
from dotenv import load_dotenv
from cryptography.hazmat.primitives import serialization
import base64
import snowflake.connector

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

# Load environment variables
load_dotenv()

def get_public_key_from_private():
    """Extract public key from our private key file."""
    key_path = os.getenv('SNOWFLAKE_PRIVATE_KEY_PATH', 'snowflake_rsa_key.der.b64')
    
    with open(key_path, 'rb') as f:
        key_data = f.read()
    
    # Handle base64 encoded keys
    if key_path.endswith('.b64'):
        key_data = base64.b64decode(key_data)
    
    # Load private key
    private_key = serialization.load_der_private_key(key_data, password=None)
    
    # Get public key
    public_key = private_key.public_key()
    
    # Different formats
    formats = {}
    
    # DER format (what we showed before)
    public_key_der = public_key.public_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )
    formats['DER_base64'] = base64.b64encode(public_key_der).decode('ascii')
    
    # PEM format
    public_key_pem = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )
    formats['PEM'] = public_key_pem.decode('ascii')
    
    # RSA format (sometimes needed)
    try:
        public_key_rsa = public_key.public_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PublicFormat.RSAPublicKey
        )
        formats['RSA_DER_base64'] = base64.b64encode(public_key_rsa).decode('ascii')
    except:
        pass
    
    return formats

def test_with_password_fallback():
    """Test if password authentication still works."""
    print("\n🔄 Testing password authentication as fallback...")
    
    account = os.getenv('SNOWFLAKE_ACCOUNT')
    user = os.getenv('SNOWFLAKE_USER') 
    password = os.getenv('SNOWFLAKE_PASSWORD')
    database = os.getenv('SNOWFLAKE_DATABASE')
    warehouse = os.getenv('SNOWFLAKE_WAREHOUSE')
    
    if not password:
        print("❌ No password configured in .env file")
        return False
    
    try:
        conn = snowflake.connector.connect(
            account=account,
            user=user,
            password=password,
            database=database,
            warehouse=warehouse,
            autocommit=True
        )
        
        cursor = conn.cursor()
        cursor.execute("SELECT CURRENT_USER(), CURRENT_ROLE()")
        result = cursor.fetchone()
        
        print(f"✅ Password authentication works!")
        print(f"   User: {result[0]}")
        print(f"   Role: {result[1]}")
        
        # Check if public key is set for this user
        cursor.execute("SHOW PARAMETERS LIKE 'RSA_PUBLIC_KEY%' IN USER SpecialKeyEveryDay")
        params = cursor.fetchall()
        
        print(f"\n🔑 RSA Public Key Parameters:")
        for param in params:
            print(f"   {param[0]}: {param[1]}")
        
        cursor.close()
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Password authentication failed: {e}")
        return False

def main():
    """Main function."""
    print("🔍 Public Key Verification Tool")
    print("=" * 40)
    
    # Show our public key formats
    print("\n📋 Public Key Formats from Private Key:")
    formats = get_public_key_from_private()
    
    print(f"\n1. DER + Base64 (most common):")
    print(f"   {formats['DER_base64']}")
    
    if 'RSA_DER_base64' in formats:
        print(f"\n2. RSA DER + Base64 (alternative):")
        print(f"   {formats['RSA_DER_base64']}")
    
    print(f"\n3. PEM format:")
    print(formats['PEM'])
    
    # Test password authentication to verify Snowflake connection
    password_works = test_with_password_fallback()
    
    if password_works:
        print(f"\n💡 Recommendations:")
        print(f"   1. Since password auth works, the Snowflake connection is fine")
        print(f"   2. The issue is likely with the public key format or registration")
        print(f"   3. Try re-registering the public key using the DER+Base64 format above")
        print(f"   4. Or temporarily use password auth while debugging")
    else:
        print(f"\n❌ Both key pair and password authentication are failing")
        print(f"   This suggests a broader connection or configuration issue")

if __name__ == "__main__":
    main()