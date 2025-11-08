#!/usr/bin/env python3
"""
SAFE verification: Check if our key matches the one currently registered in Snowflake.
This script will NOT modify anything - it only compares keys to ensure safety.
"""

import base64
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from src.sync_engine.config import Config
from src.sync_engine.database import SnowflakeConnection

def safe_key_verification():
    """Safely verify if our key matches what's registered in Snowflake."""
    
    print("🔍 SAFE KEY VERIFICATION - READ ONLY MODE")
    print("=" * 60)
    print("⚠️  This script will NOT modify anything in Snowflake!")
    print("   It only reads and compares to ensure safety.")
    print("=" * 60)
    
    # Our private key
    provided_key = """MIIEvwIBADANBgkqhkiG9w0BAQEFAASCBKkwggSlAgEAAoIBAQCyL1d9qcuKZx5y7Hk2GqhwWO4GWywp9oJlVLZKLXQc43aIENQ5QM7U40YjK3cy336uq6GSrizo/bxk4bD6xjoVdw5x3xTjmCmFU2UejEokYoUaeJK03GEuj52wp04UQXdUf1paRk+7NJwzw7y6fJBUMViMc49I14+wt6MA9AQ03UXgXCcHnTKXYkHIQeUhVXgSMlGRj1oBVq96GhizZmxf+MZdE2k6wZpgiCEjNzRNbXdk/7vrhPIGUV5+hq8yMz2RcBJmMmfiosXjzwS4mNy2T5zmzMsr+wCE0RuWPDI1+P7G/peflncU473n7ViMa/iBcv37RLwotu8ZyfYReclrAgMBAAECggEABjLithde4m2DO3NGbs0PVA079FKCqE/rl89JIi59V0A5q8UgZO5bmokVRjOEsCIr4Gopabsh5h8dElyFEUxSP2Z9sswCLPUPH5TFod1/sWFZdseknKKO6qeu0DM+YnvejjznrY8FD8dmRAS/kY/YzK9N7mDsyvLdZ8PvIGpKgJmtL5eCiBfR27L9JHPLV0rD1MG54nQeSGy2QHRgvch3p1TGMW9A9Gy9/kTkktEkXpJ6ite+8Ts7bAooqSLXEtoAsBdcosD1PRvwBLYt6pGAEq1Zq5+OPXjhubZpHvyIN/FqKzpIbTPOdduenYFKCgJfaQylV9PF9uIbj4/EcEKA+QKBgQDanTaCQujvEugXNGkw5TQ03hFzjo9AUa6d+5skBaDx827hMP+MPfksfXNXzNKf6e9Uy7gnZA/2wptBbQgkQIuU4K/KM5Sd6S5/K8Z1JDD5lS23u194DJ0u/zc15rwFxOOoyZP3xjy/KPuJGZYBIE6t6nc74Po8A8nz9oGzjexEuQKBgQDQqCoxfTIfsE0gRSBXLHRSrizHDbDt8EjhL2jB9NT26eVjWSIzLXfVnMGFdlBEcTl38FLbV8nsX1MADtDAWH2cspL7X9MFQs/o79EFnmaEE7LxhA7ecKeTM5o0YmBVhDiKXM6vNaVfKI48z/S6GDticWDA/7kFB/TQqtg7c/W1QwKBgQCvqBDrW730k1l/g7JeAl0PebvGAS9je/51nHyM1iT7JCHcudUsJ4O2Vtq+GqrGqV6P4N0IcaNOIBJF4Mjg8Cf3qQ42x3lL5NhigJcG+tyLPm2sqtbMDD6kS5deLRa4//n5XncRaOzYoKJ0B+X64620mqfRqjUG0fiMmW6gCpJkqQKBgQCopJJdp2ugsxTTFSvbaUGnJcFpLMaouUGeR3wq72BFJKxTDNKYfJJTYzwCS6r6dmzVZLcDM0QvuKfT7yWHoL39rVMgusVKhkKWaWYOXYVMEMPbcjm2TWUTk2x6FFz6IUC1i+c9M2WysIut2QJaeoVcvnhN5SG8UD7tfHgCLWoVEwKBgQCUSlQdMCH8qZf/qVSdz00k8CtpwN99S29WjVyZ2KnZUUDISbJQeaFe04xGv3ttksp8F739Yaxvoh0JbZoXUkBDLsjQ06okXwj/3OgUMMLgTQry7S3xTmli0//r8OrNKWZzxGJG7dq+jLwquunOmpd14eZ27Nc0wg1CYu6s6N0K2g=="""
    
    try:
        # Generate our public key
        der_data = base64.b64decode(provided_key)
        private_key = serialization.load_der_private_key(der_data, password=None)
        public_key = private_key.public_key()
        
        # Get our public key in the format Snowflake expects
        our_public_key_der = public_key.public_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PublicFormat.SubjectPublicKeyInfo
        )
        our_public_key_b64 = base64.b64encode(our_public_key_der).decode('utf-8')
        
        print(f"\n🔑 OUR PUBLIC KEY (base64):")
        print(f"   {our_public_key_b64}")
        print(f"   Length: {len(our_public_key_b64)} characters")
        
        # Try to connect and get the current public key from Snowflake
        print(f"\n🔍 Attempting to read current public key from Snowflake...")
        print(f"   (This uses password auth to avoid breaking key pair auth)")
        
        # Temporarily disable key pair auth to use password
        config = Config()
        sf_config = config.get_snowflake_config()
        
        # Create a password-only connection config
        import snowflake.connector
        
        password_config = {
            'user': sf_config.get('user'),
            'password': sf_config.get('password'),
            'account': sf_config.get('account'),
            'warehouse': sf_config.get('warehouse'),
            'database': sf_config.get('database'),
            'schema': sf_config.get('schema'),
            'role': sf_config.get('role')
        }
        
        # Remove None values
        password_config = {k: v for k, v in password_config.items() if v is not None}
        
        print(f"   Connecting with password auth...")
        
        try:
            conn = snowflake.connector.connect(**password_config)
            cursor = conn.cursor()
            
            # Get current user details including RSA public key
            cursor.execute("DESCRIBE USER SpecialKeyEveryDay")
            result = cursor.fetchall()
            
            current_public_key = None
            for row in result:
                if row[0] == 'RSA_PUBLIC_KEY':
                    current_public_key = row[1]
                    break
            
            if current_public_key:
                print(f"\n✅ CURRENT PUBLIC KEY IN SNOWFLAKE:")
                print(f"   {current_public_key}")
                print(f"   Length: {len(current_public_key)} characters")
                
                # Compare keys
                if current_public_key == our_public_key_b64:
                    print(f"\n🎉 KEYS MATCH! ✅")
                    print(f"   Our key is already registered in Snowflake")
                    print(f"   Safe to proceed - no ETL process will be broken!")
                    return "MATCH"
                else:
                    print(f"\n⚠️  KEYS DO NOT MATCH! ❌")
                    print(f"   Current ETL uses different key")
                    print(f"   Overwriting would BREAK your ETL process!")
                    
                    print(f"\n🔄 KEY COMPARISON:")
                    print(f"   Our key    : {our_public_key_b64[:50]}...")
                    print(f"   Current key: {current_public_key[:50]}...")
                    
                    return "DIFFERENT"
            else:
                print(f"\n❓ NO PUBLIC KEY currently set in Snowflake")
                print(f"   Safe to set our key - no existing ETL to break")
                return "NONE"
                
            conn.close()
            
        except Exception as e:
            if "MFA" in str(e) or "TOTP" in str(e):
                print(f"\n⚠️  Cannot use password auth (MFA required)")
                print(f"   Unable to safely verify current key")
                print(f"   Recommend checking with your ETL team first!")
                return "MFA_BLOCKED"
            else:
                print(f"\n❌ Connection failed: {e}")
                return "ERROR"
        
    except Exception as e:
        print(f"❌ Error during verification: {e}")
        return "ERROR"

def show_safety_recommendations(result):
    """Show safety recommendations based on verification result."""
    
    print(f"\n" + "=" * 60)
    print(f"🛡️  SAFETY RECOMMENDATIONS:")
    print(f"=" * 60)
    
    if result == "MATCH":
        print(f"✅ SAFE TO PROCEED:")
        print(f"   • Your sync engine can use the existing key")
        print(f"   • No changes needed in Snowflake")
        print(f"   • ETL process will continue working")
        
    elif result == "DIFFERENT":
        print(f"🚨 DO NOT OVERWRITE THE KEY!")
        print(f"   • Current ETL uses a different key")
        print(f"   • Overwriting would break your ETL")
        print(f"   • Options:")
        print(f"     1. Use the ETL's private key for sync")
        print(f"     2. Create a separate user for sync")
        print(f"     3. Add a second public key (RSA_PUBLIC_KEY_2)")
        
    elif result == "NONE":
        print(f"✅ SAFE TO SET KEY:")
        print(f"   • No existing key to overwrite")
        print(f"   • Can safely set our public key")
        print(f"   • No ETL process to break")
        
    elif result == "MFA_BLOCKED":
        print(f"⚠️  VERIFICATION BLOCKED:")
        print(f"   • Cannot verify due to MFA requirement")
        print(f"   • Recommend coordinating with ETL team")
        print(f"   • Check if they use SpecialKeyEveryDay user")
        
    else:
        print(f"❌ VERIFICATION FAILED:")
        print(f"   • Could not safely verify")
        print(f"   • Do not proceed without manual verification")

if __name__ == "__main__":
    result = safe_key_verification()
    show_safety_recommendations(result)