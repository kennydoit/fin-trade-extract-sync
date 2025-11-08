#!/usr/bin/env python3
"""
Fix economic indicators sync by dropping and recreating the table with proper handling
"""

import snowflake.connector
import psycopg2
import os
from cryptography.hazmat.primitives import serialization
import base64

def get_snowflake_connection():
    """Create Snowflake connection using RSA key authentication"""
    try:
        # Load the base64 encoded private key
        key_file_path = 'snowflake_rsa_key.corrected.der.b64'
        
        with open(key_file_path, 'r', encoding='utf-8-sig') as f:
            key_content = f.read().strip()
        
        # Decode the base64 key
        key_data = base64.b64decode(key_content)
        
        # Load the private key
        private_key = serialization.load_der_private_key(key_data, password=None)
        
        # Convert to DER format for Snowflake
        pkb = private_key.private_bytes(
            encoding=serialization.Encoding.DER,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        )
        
        # Connect to Snowflake
        conn = snowflake.connector.connect(
            account='GIDLNKY-MBC80835',
            user='ETL_USER',
            database='FIN_TRADE_EXTRACT',
            schema='RAW',
            warehouse='FIN_TRADE_WH',
            private_key=pkb,
            autocommit=True
        )
        
        return conn
        
    except Exception as e:
        print(f"Failed to connect to Snowflake: {e}")
        raise

def get_postgres_connection():
    """Create PostgreSQL connection"""
    try:
        conn = psycopg2.connect(
            host="localhost",
            database="fin_trade_extract_sync", 
            user="postgres",
            password="Glaeken01."
        )
        return conn
    except Exception as e:
        print(f"Failed to connect to PostgreSQL: {e}")
        raise

def main():
    print("🔧 Fixing economic_indicators sync issue...")
    
    # Initialize connections
    sf_conn = get_snowflake_connection()
    pg_conn = get_postgres_connection()
    
    try:
        # Step 1: Check if table exists and drop it
        print("\n1️⃣ Checking for existing economic_indicators table...")
        
        pg_cursor = pg_conn.cursor()
        
        check_query = """
        SELECT EXISTS (
            SELECT FROM information_schema.tables 
            WHERE table_schema = 'raw' 
            AND table_name = 'economic_indicators'
        );
        """
        
        pg_cursor.execute(check_query)
        exists = pg_cursor.fetchone()[0]
        
        if exists:
            print("   📋 Found existing economic_indicators table - dropping it...")
            drop_query = "DROP TABLE IF EXISTS raw.economic_indicators CASCADE;"
            pg_cursor.execute(drop_query)
            pg_conn.commit()
            print("   ✅ Table dropped successfully")
        else:
            print("   ℹ️  No existing table found")
        
        # Step 2: Get table structure from Snowflake
        print("\n2️⃣ Analyzing economic_indicators structure...")
        
        sf_cursor = sf_conn.cursor()
        describe_query = "DESCRIBE TABLE RAW.ECONOMIC_INDICATORS;"
        sf_cursor.execute(describe_query)
        columns_info = sf_cursor.fetchall()
        
        print(f"   📊 Found {len(columns_info)} columns")
        for col in columns_info[:5]:  # Show first 5 columns
            print(f"      - {col[0]}: {col[1]} ({'NOT NULL' if col[3] == 'N' else 'NULLABLE'})")
        
        # Step 3: Create table with all columns nullable (to handle real-world NULLs)
        print("\n3️⃣ Creating table with optimized schema...")
        
        create_columns = []
        for col in columns_info:
            col_name = col[0].lower()
            col_type = col[1].upper()
            
            # Map Snowflake types to PostgreSQL with all nullable
            if 'VARCHAR' in col_type:
                # PostgreSQL max VARCHAR is 10485760, but use TEXT for large fields
                if '(' in col_type:
                    size = int(col_type.split('(')[1].split(')')[0])
                    if size > 10485760:
                        pg_type = 'TEXT'
                    else:
                        pg_type = f'VARCHAR({min(size, 10485760)})'
                else:
                    pg_type = 'VARCHAR(255)'
            elif col_type in ['NUMBER', 'FLOAT', 'DOUBLE']:
                pg_type = 'NUMERIC'
            elif col_type == 'DATE':
                pg_type = 'DATE'
            elif col_type.startswith('TIMESTAMP'):
                pg_type = 'TIMESTAMP'
            elif col_type == 'BOOLEAN':
                pg_type = 'BOOLEAN'
            else:
                pg_type = 'TEXT'
            
            # Make all columns nullable for real-world data
            create_columns.append(f'"{col_name}" {pg_type}')
        
        create_table_sql = f"""
        CREATE TABLE raw.economic_indicators (
            {','.join(create_columns)}
        );
        """
        
        pg_cursor.execute(create_table_sql)
        pg_conn.commit()
        print("   ✅ Table created successfully with nullable columns")
        
        # Step 4: Get total count from Snowflake
        print("\n4️⃣ Getting source data count...")
        count_query = "SELECT COUNT(*) FROM RAW.ECONOMIC_INDICATORS;"
        sf_cursor.execute(count_query)
        total_count = sf_cursor.fetchone()[0]
        print(f"   📊 Source has {total_count:,} records")
        
        # Step 5: Sync with smaller batch size for complex parameters
        print("\n5️⃣ Starting optimized sync with smaller batches...")
        
        # Use smaller batch size for complex parameter handling
        batch_size = 500  # Reduced from default 1000
        processed = 0
        
        while processed < total_count:
            print(f"   🔄 Processing batch {processed:,} - {min(processed + batch_size, total_count):,}")
            
            # Fetch batch from Snowflake
            select_query = f"""
            SELECT * FROM RAW.ECONOMIC_INDICATORS 
            ORDER BY DATE, INDICATOR_NAME  -- Use consistent ordering
            LIMIT {batch_size} OFFSET {processed}
            """
            
            sf_cursor.execute(select_query)
            rows = sf_cursor.fetchall()
            
            if not rows:
                break
            
            # Build parameterized insert with explicit column names
            column_names = [col[0].lower() for col in columns_info]
            placeholders = ', '.join(['%s'] * len(column_names))
            
            insert_query = f"""
            INSERT INTO raw.economic_indicators ({', '.join(f'"{col}"' for col in column_names)})
            VALUES ({placeholders})
            """
            
            # Execute batch insert with proper parameter handling
            try:
                pg_cursor.executemany(insert_query, rows)
                pg_conn.commit()
                processed += len(rows)
                
                # Progress update
                progress = (processed / total_count) * 100
                print(f"      ✅ Inserted {len(rows)} rows - Progress: {progress:.1f}%")
                
            except Exception as e:
                print(f"      ❌ Batch failed at offset {processed}: {e}")
                # Try individual inserts for this batch
                print(f"      🔄 Attempting individual row inserts...")
                
                success_count = 0
                for i, row in enumerate(rows):
                    try:
                        pg_cursor.execute(insert_query, row)
                        pg_conn.commit()
                        success_count += 1
                    except Exception as row_e:
                        print(f"         ❌ Row {i} failed: {row_e}")
                        pg_conn.rollback()
                
                processed += success_count
                print(f"      ✅ Individual inserts: {success_count}/{len(rows)} successful")
        
        # Step 6: Final verification
        print("\n6️⃣ Final verification...")
        
        final_count_query = "SELECT COUNT(*) FROM raw.economic_indicators;"
        pg_cursor.execute(final_count_query)
        final_count = pg_cursor.fetchone()[0]
        
        print(f"   📊 Final count: {final_count:,} records")
        print(f"   📈 Success rate: {(final_count/total_count)*100:.1f}%")
        
        if final_count == total_count:
            print("   🎉 economic_indicators sync completed successfully!")
        else:
            print(f"   ⚠️  Partial sync: {final_count:,}/{total_count:,} records")
        
    except Exception as e:
        print(f"❌ Error during economic_indicators fix: {e}")
        return False
    
    finally:
        sf_conn.close()
        pg_conn.close()
    
    return True

if __name__ == "__main__":
    import sys
    success = main()
    if success:
        print("\n✅ economic_indicators fix completed!")
    else:
        print("\n❌ economic_indicators fix failed!")
        sys.exit(1)