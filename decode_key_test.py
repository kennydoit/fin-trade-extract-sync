#!/usr/bin/env python3
"""Test script to decode the key file like your ETL process does."""

import base64
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

def decode_like_etl():
    """Decode the key file exactly like your ETL GitHub Action does."""
    
    # Step 1: Read the base64 content (like your secrets.SNOWFLAKE_PRIVATE_KEY_DER_B64)
    b64_file = Path("snowflake_rsa_key.der.b64")
    if not b64_file.exists():
        print(f"❌ File not found: {b64_file}")
        return
        
    print(f"📁 Reading base64 content from: {b64_file}")
    with open(b64_file, 'r') as f:
        b64_content = f.read().strip()
    
    print(f"📏 Base64 content length: {len(b64_content)} characters")
    print(f"🔤 Base64 preview: {b64_content[:50]}...")
    
    # Step 2: Decode base64 to DER (like: echo "$content" | base64 -d > snowflake_rsa_key.der)
    try:
        der_data = base64.b64decode(b64_content)
        print(f"✅ Base64 decoded successfully to {len(der_data)} bytes")
        
        # Step 3: Save as .der file (like your ETL does)
        der_file = Path("snowflake_rsa_key.der")
        with open(der_file, 'wb') as f:
            f.write(der_data)
        print(f"💾 Saved decoded DER to: {der_file}")
        
        # Step 4: Load the DER file (this is what our sync engine should do)
        private_key = serialization.load_der_private_key(
            der_data,
            password=None,
        )
        
        print(f"🔑 Successfully loaded private key:")
        print(f"   - Key size: {private_key.key_size} bits")
        print(f"   - Key type: {type(private_key).__name__}")
        
        # Step 5: Generate public key for comparison
        public_key = private_key.public_key()
        public_pem = public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        ).decode('utf-8')
        
        print(f"\n📋 Public key that should be registered in Snowflake:")
        print(public_pem)
        
        return True
        
    except Exception as e:
        print(f"❌ Failed to decode/load key: {e}")
        return False

if __name__ == "__main__":
    print("🔍 Testing key decoding like ETL process...")
    decode_like_etl()