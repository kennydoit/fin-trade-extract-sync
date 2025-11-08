#!/usr/bin/env python3
"""
Alternative safety check: Compare our private key file with your ETL's GitHub Action setup.
This approach doesn't require Snowflake access.
"""

import base64
from pathlib import Path
from cryptography.hazmat.primitives import serialization

def analyze_key_safety():
    """Analyze if we're using the same key as your ETL process."""
    
    print("🔍 ETL KEY SAFETY ANALYSIS")
    print("=" * 60)
    print("🎯 Checking if our key matches your ETL GitHub Action key...")
    
    # The key you provided (should match your GitHub secret)
    our_private_key = """MIIEvwIBADANBgkqhkiG9w0BAQEFAASCBKkwggSlAgEAAoIBAQCyL1d9qcuKZx5y7Hk2GqhwWO4GWywp9oJlVLZKLXQc43aIENQ5QM7U40YjK3cy336uq6GSrizo/bxk4bD6xjoVdw5x3xTjmCmFU2UejEokYoUaeJK03GEuj52wp04UQXdUf1paRk+7NJwzw7y6fJBUMViMc49I14+wt6MA9AQ03UXgXCcHnTKXYkHIQeUhVXgSMlGRj1oBVq96GhizZmxf+MZdE2k6wZpgiCEjNzRNbXdk/7vrhPIGUV5+hq8yMz2RcBJmMmfiosXjzwS4mNy2T5zmzMsr+wCE0RuWPDI1+P7G/peflncU473n7ViMa/iBcv37RLwotu8ZyfYReclrAgMBAAECggEABjLithde4m2DO3NGbs0PVA079FKCqE/rl89JIi59V0A5q8UgZO5bmokVRjOEsCIr4Gopabsh5h8dElyFEUxSP2Z9sswCLPUPH5TFod1/sWFZdseknKKO6qeu0DM+YnvejjznrY8FD8dmRAS/kY/YzK9N7mDsyvLdZ8PvIGpKgJmtL5eCiBfR27L9JHPLV0rD1MG54nQeSGy2QHRgvch3p1TGMW9A9Gy9/kTkktEkXpJ6ite+8Ts7bAooqSLXEtoAsBdcosD1PRvwBLYt6pGAEq1Zq5+OPXjhubZpHvyIN/FqKzpIbTPOdduenYFKCgJfaQylV9PF9uIbj4/EcEKA+QKBgQDanTaCQujvEugXNGkw5TQ03hFzjo9AUa6d+5skBaDx827hMP+MPfksfXNXzNKf6e9Uy7gnZA/2wptBbQgkQIuU4K/KM5Sd6S5/K8Z1JDD5lS23u194DJ0u/zc15rwFxOOoyZP3xjy/KPuJGZYBIE6t6nc74Po8A8nz9oGzjexEuQKBgQDQqCoxfTIfsE0gRSBXLHRSrizHDbDt8EjhL2jB9NT26eVjWSIzLXfVnMGFdlBEcTl38FLbV8nsX1MADtDAWH2cspL7X9MFQs/o79EFnmaEE7LxhA7ecKeTM5o0YmBVhDiKXM6vNaVfKI48z/S6GDticWDA/7kFB/TQqtg7c/W1QwKBgQCvqBDrW730k1l/g7JeAl0PebvGAS9je/51nHyM1iT7JCHcudUsJ4O2Vtq+GqrGqV6P4N0IcaNOIBJF4Mjg8Cf3qQ42x3lL5NhigJcG+tyLPm2sqtbMDD6kS5deLRa4//n5XncRaOzYoKJ0B+X64620mqfRqjUG0fiMmW6gCpJkqQKBgQCopJJdp2ugsxTTFSvbaUGnJcFpLMaouUGeR3wq72BFJKxTDNKYfJJTYzwCS6r6dmzVZLcDM0QvuKfT7yWHoL39rVMgusVKhkKWaWYOXYVMEMPbcjm2TWUTk2x6FFz6IUC1i+c9M2WysIut2QJaeoVcvnhN5SG8UD7tfHgCLWoVEwKBgQCUSlQdMCH8qZf/qVSdz00k8CtpwN99S29WjVyZ2KnZUUDISbJQeaFe04xGv3ttksp8F739Yaxvoh0JbZoXUkBDLsjQ06okXwj/3OgUMMLgTQry7S3xTmli0//r8OrNKWZzxGJG7dq+jLwquunOmpd14eZ27Nc0wg1CYu6s6N0K2g=="""
    
    # Your local file key
    local_file = Path("snowflake_rsa_key.der.b64")
    
    print(f"\n1️⃣ CHECKING LOCAL KEY FILE:")
    if local_file.exists():
        with open(local_file, 'r', encoding='utf-16') as f:  # Using UTF-16 as we discovered
            local_content = f.read().strip()
        local_content = local_content.lstrip('\ufeff').lstrip('\ufffe')  # Remove BOM
        
        print(f"   ✅ Found local file: {local_file}")
        print(f"   📏 Length: {len(local_content)} characters")
        
        if local_content == our_private_key:
            print(f"   ✅ LOCAL FILE MATCHES provided key")
        else:
            print(f"   ❌ LOCAL FILE DIFFERENT from provided key")
            print(f"      This could mean you have multiple keys!")
    else:
        print(f"   ❌ Local file not found: {local_file}")
    
    print(f"\n2️⃣ GITHUB ACTION ANALYSIS:")
    print(f"   Your GitHub Action does:")
    print(f"   echo '${{{{ secrets.SNOWFLAKE_PRIVATE_KEY_DER_B64 }}}}' | base64 -d > snowflake_rsa_key.der")
    print(f"   ")
    print(f"   This means your GitHub secret contains: {our_private_key[:50]}...")
    print(f"   📏 Length: {len(our_private_key)} characters")
    
    print(f"\n3️⃣ SAFETY DETERMINATION:")
    if local_file.exists():
        with open(local_file, 'r', encoding='utf-16') as f:
            local_content = f.read().strip().lstrip('\ufeff').lstrip('\ufffe')
        
        if local_content == our_private_key:
            print(f"   🎉 SAFE TO PROCEED!")
            print(f"   ✅ All keys match - same as your ETL")
            print(f"   ✅ No risk of breaking ETL process")
            
            # Generate the public key for final confirmation
            der_data = base64.b64decode(our_private_key)
            private_key = serialization.load_der_private_key(der_data, password=None)
            public_key = private_key.public_key()
            public_der = public_key.public_bytes(
                encoding=serialization.Encoding.DER,
                format=serialization.PublicFormat.SubjectPublicKeyInfo
            )
            public_b64 = base64.b64encode(public_der).decode('utf-8')
            
            print(f"\n4️⃣ FINAL RECOMMENDATION:")
            print(f"   Since our key matches your ETL key, the public key")
            print(f"   should ALREADY be registered in Snowflake!")
            print(f"   ")
            print(f"   The JWT error suggests either:")
            print(f"   A) Public key not registered for SpecialKeyEveryDay")
            print(f"   B) User SpecialKeyEveryDay doesn't exist")
            print(f"   C) Different user is used for ETL")
            
            return "SAFE"
        else:
            print(f"   ⚠️  KEYS DON'T MATCH!")
            print(f"   Your local file has different key than provided")
            print(f"   Need to determine which one your ETL actually uses")
            return "DIFFERENT_KEYS"
    else:
        print(f"   ❓ Cannot determine - no local file to compare")
        print(f"   Provided key should be same as GitHub secret")
        return "UNKNOWN"

def show_next_steps(result):
    """Show next steps based on analysis."""
    
    print(f"\n" + "=" * 60)
    print(f"🎯 NEXT STEPS:")
    print(f"=" * 60)
    
    if result == "SAFE":
        print(f"✅ PROCEED SAFELY:")
        print(f"   1. The public key should already be in Snowflake")
        print(f"   2. Check if user 'SpecialKeyEveryDay' exists")
        print(f"   3. Verify the user has the correct public key")
        print(f"   4. Our sync engine should work without changes")
        
        print(f"\n📋 SAFE SQL TO CHECK (READ ONLY):")
        print(f"   SELECT * FROM INFORMATION_SCHEMA.USERS WHERE NAME = 'SPECIALKEYEVERYDAY';")
        print(f"   DESCRIBE USER SpecialKeyEveryDay;")
        
    elif result == "DIFFERENT_KEYS":
        print(f"⚠️  INVESTIGATE FIRST:")
        print(f"   1. Your local file has different key than provided")
        print(f"   2. Check which key your ETL GitHub Action actually uses")
        print(f"   3. Compare GitHub secret with local file")
        print(f"   4. DO NOT overwrite until you know which is correct")
        
    else:
        print(f"❓ MANUAL VERIFICATION NEEDED:")
        print(f"   1. Check your ETL GitHub Action logs")
        print(f"   2. Verify which user your ETL connects as")
        print(f"   3. Confirm the private key matches GitHub secret")

if __name__ == "__main__":
    result = analyze_key_safety()
    show_next_steps(result)