#!/usr/bin/env python3
"""Show the exact public key format for Snowflake registration."""

import base64
from pathlib import Path
from cryptography.hazmat.primitives import serialization

# The working private key
PROVIDED_PRIVATE_KEY = """MIIEvwIBADANBgkqhkiG9w0BAQEFAASCBKkwggSlAgEAAoIBAQCyL1d9qcuKZx5y7Hk2GqhwWO4GWywp9oJlVLZKLXQc43aIENQ5QM7U40YjK3cy336uq6GSrizo/bxk4bD6xjoVdw5x3xTjmCmFU2UejEokYoUaeJK03GEuj52wp04UQXdUf1paRk+7NJwzw7y6fJBUMViMc49I14+wt6MA9AQ03UXgXCcHnTKXYkHIQeUhVXgSMlGRj1oBVq96GhizZmxf+MZdE2k6wZpgiCEjNzRNbXdk/7vrhPIGUV5+hq8yMz2RcBJmMmfiosXjzwS4mNy2T5zmzMsr+wCE0RuWPDI1+P7G/peflncU473n7ViMa/iBcv37RLwotu8ZyfYReclrAgMBAAECggEABjLithde4m2DO3NGbs0PVA079FKCqE/rl89JIi59V0A5q8UgZO5bmokVRjOEsCIr4Gopabsh5h8dElyFEUxSP2Z9sswCLPUPH5TFod1/sWFZdseknKKO6qeu0DM+YnvejjznrY8FD8dmRAS/kY/YzK9N7mDsyvLdZ8PvIGpKgJmtL5eCiBfR27L9JHPLV0rD1MG54nQeSGy2QHRgvch3p1TGMW9A9Gy9/kTkktEkXpJ6ite+8Ts7bAooqSLXEtoAsBdcosD1PRvwBLYt6pGAEq1Zq5+OPXjhubZpHvyIN/FqKzpIbTPOdduenYFKCgJfaQylV9PF9uIbj4/EcEKA+QKBgQDanTaCQujvEugXNGkw5TQ03hFzjo9AUa6d+5skBaDx827hMP+MPfksfXNXzNKf6e9Uy7gnZA/2wptBbQgkQIuU4K/KM5Sd6S5/K8Z1JDD5lS23u194DJ0u/zc15rwFxOOoyZP3xjy/KPuJGZYBIE6t6nc74Po8A8nz9oGzjexEuQKBgQDQqCoxfTIfsE0gRSBXLHRSrizHDbDt8EjhL2jB9NT26eVjWSIzLXfVnMGFdlBEcTl38FLbV8nsX1MADtDAWH2cspL7X9MFQs/o79EFnmaEE7LxhA7ecKeTM5o0YmBVhDiKXM6vNaVfKI48z/S6GDticWDA/7kFB/TQqtg7c/W1QwKBgQCvqBDrW730k1l/g7JeAl0PebvGAS9je/51nHyM1iT7JCHcudUsJ4O2Vtq+GqrGqV6P4N0IcaNOIBJF4Mjg8Cf3qQ42x3lL5NhigJcG+tyLPm2sqtbMDD6kS5deLRa4//n5XncRaOzYoKJ0B+X64620mqfRqjUG0fiMmW6gCpJkqQKBgQCopJJdp2ugsxTTFSvbaUGnJcFpLMaouUGeR3wq72BFJKxTDNKYfJJTYzwCS6r6dmzVZLcDM0QvuKfT7yWHoL39rVMgusVKhkKWaWYOXYVMEMPbcjm2TWUTk2x6FFz6IUC1i+c9M2WysIut2QJaeoVcvnhN5SG8UD7tfHgCLWoVEwKBgQCUSlQdMCH8qZf/qVSdz00k8CtpwN99S29WjVyZ2KnZUUDISbJQeaFe04xGv3ttksp8F739Yaxvoh0JbZoXUkBDLsjQ06okXwj/3OgUMMLgTQry7S3xTmli0//r8OrNKWZzxGJG7dq+jLwquunOmpd14eZ27Nc0wg1CYu6s6N0K2g=="""

def show_snowflake_public_key_format():
    """Show the exact public key format needed for Snowflake."""
    
    print("🔍 Generating Snowflake public key format...")
    
    # Decode the private key
    der_data = base64.b64decode(PROVIDED_PRIVATE_KEY)
    private_key = serialization.load_der_private_key(der_data, password=None)
    
    # Generate public key
    public_key = private_key.public_key()
    
    # Format 1: PEM format (with headers)
    public_pem = public_key.public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode('utf-8')
    
    # Format 2: DER format (raw binary, then base64)
    public_der = public_key.public_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo
    )
    public_der_b64 = base64.b64encode(public_der).decode('utf-8')
    
    # Format 3: Just the base64 content without PEM headers
    pem_lines = public_pem.strip().split('\n')
    public_content_only = ''.join(pem_lines[1:-1])  # Remove BEGIN/END lines
    
    print("\n📋 PUBLIC KEY FORMATS FOR SNOWFLAKE:")
    print("=" * 60)
    
    print("\n1️⃣ PEM FORMAT (with headers):")
    print(public_pem)
    
    print("\n2️⃣ BASE64 CONTENT ONLY (what Snowflake usually expects):")
    print(public_content_only)
    
    print("\n3️⃣ DER FORMAT (base64 encoded):")
    print(public_der_b64)
    
    print("\n" + "=" * 60)
    print("🎯 FOR SNOWFLAKE REGISTRATION:")
    print("   - Go to Admin → Users & Roles → Users")
    print("   - Find user: SpecialKeyEveryDay") 
    print("   - Set RSA Public Key to format #2 (base64 content only)")
    print("   - Make sure there are NO spaces or line breaks")
    
    print(f"\n📏 Key lengths:")
    print(f"   - PEM format: {len(public_pem)} characters")
    print(f"   - Content only: {len(public_content_only)} characters")
    print(f"   - DER base64: {len(public_der_b64)} characters")
    
    # Save formats to files for easy copy-paste
    with open("public_key_pem.txt", "w") as f:
        f.write(public_pem)
    with open("public_key_content_only.txt", "w") as f:
        f.write(public_content_only)
    with open("public_key_der_b64.txt", "w") as f:
        f.write(public_der_b64)
    
    print(f"\n💾 Saved formats to files:")
    print(f"   - public_key_pem.txt")
    print(f"   - public_key_content_only.txt")  
    print(f"   - public_key_der_b64.txt")

if __name__ == "__main__":
    show_snowflake_public_key_format()