#!/usr/bin/env python3
"""Test the provided private key against our file and Snowflake authentication."""

import base64
import os
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from src.sync_engine.config import Config
from src.sync_engine.database import SnowflakeConnection

# The private key you provided
PROVIDED_PRIVATE_KEY = """MIIEvwIBADANBgkqhkiG9w0BAQEFAASCBKkwggSlAgEAAoIBAQCyL1d9qcuKZx5y7Hk2GqhwWO4GWywp9oJlVLZKLXQc43aIENQ5QM7U40YjK3cy336uq6GSrizo/bxk4bD6xjoVdw5x3xTjmCmFU2UejEokYoUaeJK03GEuj52wp04UQXdUf1paRk+7NJwzw7y6fJBUMViMc49I14+wt6MA9AQ03UXgXCcHnTKXYkHIQeUhVXgSMlGRj1oBVq96GhizZmxf+MZdE2k6wZpgiCEjNzRNbXdk/7vrhPIGUV5+hq8yMz2RcBJmMmfiosXjzwS4mNy2T5zmzMsr+wCE0RuWPDI1+P7G/peflncU473n7ViMa/iBcv37RLwotu8ZyfYReclrAgMBAAECggEABjLithde4m2DO3NGbs0PVA079FKCqE/rl89JIi59V0A5q8UgZO5bmokVRjOEsCIr4Gopabsh5h8dElyFEUxSP2Z9sswCLPUPH5TFod1/sWFZdseknKKO6qeu0DM+YnvejjznrY8FD8dmRAS/kY/YzK9N7mDsyvLdZ8PvIGpKgJmtL5eCiBfR27L9JHPLV0rD1MG54nQeSGy2QHRgvch3p1TGMW9A9Gy9/kTkktEkXpJ6ite+8Ts7bAooqSLXEtoAsBdcosD1PRvwBLYt6pGAEq1Zq5+OPXjhubZpHvyIN/FqKzpIbTPOdduenYFKCgJfaQylV9PF9uIbj4/EcEKA+QKBgQDanTaCQujvEugXNGkw5TQ03hFzjo9AUa6d+5skBaDx827hMP+MPfksfXNXzNKf6e9Uy7gnZA/2wptBbQgkQIuU4K/KM5Sd6S5/K8Z1JDD5lS23u194DJ0u/zc15rwFxOOoyZP3xjy/KPuJGZYBIE6t6nc74Po8A8nz9oGzjexEuQKBgQDQqCoxfTIfsE0gRSBXLHRSrizHDbDt8EjhL2jB9NT26eVjWSIzLXfVnMGFdlBEcTl38FLbV8nsX1MADtDAWH2cspL7X9MFQs/o79EFnmaEE7LxhA7ecKeTM5o0YmBVhDiKXM6vNaVfKI48z/S6GDticWDA/7kFB/TQqtg7c/W1QwKBgQCvqBDrW730k1l/g7JeAl0PebvGAS9je/51nHyM1iT7JCHcudUsJ4O2Vtq+GqrGqV6P4N0IcaNOIBJF4Mjg8Cf3qQ42x3lL5NhigJcG+tyLPm2sqtbMDD6kS5deLRa4//n5XncRaOzYoKJ0B+X64620mqfRqjUG0fiMmW6gCpJkqQKBgQCopJJdp2ugsxTTFSvbaUGnJcFpLMaouUGeR3wq72BFJKxTDNKYfJJTYzwCS6r6dmzVZLcDM0QvuKfT7yWHoL39rVMgusVKhkKWaWYOXYVMEMPbcjm2TWUTk2x6FFz6IUC1i+c9M2WysIut2QJaeoVcvnhN5SG8UD7tfHgCLWoVEwKBgQCUSlQdMCH8qZf/qVSdz00k8CtpwN99S29WjVyZ2KnZUUDISbJQeaFe04xGv3ttksp8F739Yaxvoh0JbZoXUkBDLsjQ06okXwj/3OgUMMLgTQry7S3xTmli0//r8OrNKWZzxGJG7dq+jLwquunOmpd14eZ27Nc0wg1CYu6s6N0K2g=="""

def test_provided_key():
    """Test the provided private key."""
    
    print("🔍 Testing the provided private key...")
    
    try:
        # Decode the provided key
        der_data = base64.b64decode(PROVIDED_PRIVATE_KEY)
        
        # Load as private key
        private_key = serialization.load_der_private_key(
            der_data,
            password=None,
        )
        
        print(f"✅ Successfully loaded provided private key:")
        print(f"   - Key size: {private_key.key_size} bits")
        print(f"   - Key type: {type(private_key).__name__}")
        
        # Generate public key
        public_key = private_key.public_key()
        public_pem = public_key.public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        ).decode('utf-8')
        
        print(f"\n📋 Public key for this private key:")
        print(public_pem)
        
        # Compare with our existing file
        existing_file = Path("snowflake_rsa_key.corrected.der.b64")
        if existing_file.exists():
            with open(existing_file, 'r') as f:
                existing_content = f.read().strip()
            
            print(f"\n🔄 Comparing with existing file content...")
            if existing_content == PROVIDED_PRIVATE_KEY:
                print("✅ PROVIDED KEY MATCHES existing corrected file!")
            else:
                print("❌ Keys don't match - provided key is different")
                print(f"   Existing length: {len(existing_content)}")
                print(f"   Provided length: {len(PROVIDED_PRIVATE_KEY)}")
        
        # Save the provided key for testing
        new_key_file = Path("snowflake_rsa_key.provided.der.b64")
        with open(new_key_file, 'w') as f:
            f.write(PROVIDED_PRIVATE_KEY)
        print(f"💾 Saved provided key to: {new_key_file}")
        
        return True
        
    except Exception as e:
        print(f"❌ Failed to process provided key: {e}")
        return False

def test_auth_with_provided_key():
    """Test Snowflake authentication with the provided key."""
    
    print("\n🔑 Testing Snowflake authentication with provided key...")
    
    # Set environment to use the provided key
    provided_key_file = Path("snowflake_rsa_key.provided.der.b64")
    os.environ['SNOWFLAKE_PRIVATE_KEY_PATH'] = str(provided_key_file.absolute())
    
    try:
        config = Config()
        sf_connection = SnowflakeConnection(config)
        
        with sf_connection.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT CURRENT_USER(), CURRENT_ROLE(), CURRENT_WAREHOUSE()")
            result = cursor.fetchone()
            
            print("🎉 AUTHENTICATION SUCCESSFUL!")
            print(f"   - User: {result[0]}")
            print(f"   - Role: {result[1]}")  
            print(f"   - Warehouse: {result[2]}")
            
            return True
            
    except Exception as e:
        print(f"❌ Authentication failed: {e}")
        return False

if __name__ == "__main__":
    if test_provided_key():
        test_auth_with_provided_key()