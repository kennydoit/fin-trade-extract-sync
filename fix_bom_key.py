#!/usr/bin/env python3
"""Test script to properly handle BOM and decode the key file."""

import base64
from pathlib import Path
from cryptography.hazmat.primitives import serialization
import codecs

def decode_with_bom_handling():
    """Handle BOM and decode the key file properly."""
    
    b64_file = Path("snowflake_rsa_key.der.b64")
    if not b64_file.exists():
        print(f"❌ File not found: {b64_file}")
        return
    
    print(f"📁 Reading file with BOM handling: {b64_file}")
    
    # Try different encodings to handle BOM
    encodings = ['utf-8-sig', 'utf-16', 'utf-8', 'latin1']
    
    for encoding in encodings:
        try:
            print(f"🔄 Trying encoding: {encoding}")
            with open(b64_file, 'r', encoding=encoding) as f:
                content = f.read().strip()
            
            # Remove any BOM characters manually if still present
            content = content.lstrip('\ufeff').lstrip('\ufffe')
            
            print(f"📏 Content length after BOM removal: {len(content)} characters")
            print(f"🔤 Content preview: {content[:50]}...")
            
            # Check if it's valid base64 by trying to decode
            der_data = base64.b64decode(content)
            print(f"✅ Base64 decoded successfully with {encoding}: {len(der_data)} bytes")
            
            # Try to load as private key
            private_key = serialization.load_der_private_key(
                der_data,
                password=None,
            )
            
            print(f"🔑 Successfully loaded private key with {encoding}:")
            print(f"   - Key size: {private_key.key_size} bits")
            print(f"   - Key type: {type(private_key).__name__}")
            
            # Save the corrected version
            corrected_file = Path("snowflake_rsa_key.corrected.der.b64")
            with open(corrected_file, 'w', encoding='utf-8') as f:
                f.write(content)
            print(f"💾 Saved corrected base64 to: {corrected_file}")
            
            # Save the DER version
            der_file = Path("snowflake_rsa_key.der")
            with open(der_file, 'wb') as f:
                f.write(der_data)
            print(f"💾 Saved decoded DER to: {der_file}")
            
            # Generate public key
            public_key = private_key.public_key()
            public_pem = public_key.public_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PublicFormat.SubjectPublicKeyInfo
            ).decode('utf-8')
            
            print(f"\n📋 Public key for Snowflake registration:")
            print(public_pem)
            
            return True
            
        except Exception as e:
            print(f"❌ Failed with {encoding}: {e}")
            continue
    
    print("❌ All encodings failed!")
    return False

if __name__ == "__main__":
    print("🔍 Testing key decoding with BOM handling...")
    decode_with_bom_handling()