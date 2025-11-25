#!/usr/bin/env python3
"""
Create local pg_etl_watermarks table from the synced etl_watermarks data.
This script runs the SQL that creates the comparison table for delta updates.
"""

import sys
from pathlib import Path

# Add parent directory to path so we can import from src
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.sync_engine.config import Config
from src.sync_engine.database import PostgreSQLConnection

def create_local_watermarks():
    """Execute the SQL script to create pg_etl_watermarks."""
    
    print("🔧 CREATING LOCAL PG_ETL_WATERMARKS TABLE")
    print("=" * 50)
    
    # Read the SQL file
    sql_file = Path(__file__).parent / "create_local_watermarks.sql"
    
    if not sql_file.exists():
        print(f"❌ SQL file not found: {sql_file}")
        return False
    
    print(f"   📋 Reading SQL from: {sql_file.name}")
    
    with open(sql_file, 'r') as f:
        sql_content = f.read()
    
    # Split SQL into individual statements (handle multi-line statements)
    # We'll execute the entire content as one block since it has dependencies
    
    config = Config()
    pg_connection = PostgreSQLConnection(config)
    
    try:
        with pg_connection.get_connection() as conn:
            cursor = conn.cursor()
            
            print("   🔄 Executing SQL statements...")
            
            # Execute the entire SQL content
            cursor.execute(sql_content)
            conn.commit()
            
            # Verify the table was created
            cursor.execute("""
                SELECT COUNT(*) FROM information_schema.tables 
                WHERE table_schema = 'raw' AND table_name = 'pg_etl_watermarks'
            """)
            
            table_exists = cursor.fetchone()[0] > 0
            
            if table_exists:
                # Get record count
                cursor.execute("SELECT COUNT(*) FROM raw.pg_etl_watermarks")
                record_count = cursor.fetchone()[0]
                
                print(f"   ✅ pg_etl_watermarks table created successfully")
                print(f"   📊 Total records: {record_count:,}")
                
                # Show summary of update eligibility
                cursor.execute("""
                    SELECT update_eligible, COUNT(*) as count
                    FROM raw.pg_etl_watermarks
                    GROUP BY update_eligible
                    ORDER BY update_eligible
                """)
                
                eligibility_summary = cursor.fetchall()
                
                if eligibility_summary:
                    print(f"\n   📈 Update Eligibility Summary:")
                    for status, count in eligibility_summary:
                        print(f"      • {status}: {count:,} symbols")
                
                # Show summary by table name
                cursor.execute("""
                    SELECT table_name, update_eligible, COUNT(*) as count
                    FROM raw.pg_etl_watermarks
                    GROUP BY table_name, update_eligible
                    ORDER BY table_name, update_eligible
                """)
                
                table_summary = cursor.fetchall()
                
                if table_summary:
                    print(f"\n   📊 Update Eligibility by Table:")
                    current_table = None
                    for table_name, status, count in table_summary:
                        if table_name != current_table:
                            current_table = table_name
                            print(f"\n      {table_name}:")
                        print(f"         • {status}: {count:,} symbols")
                
                return True
            else:
                print(f"   ❌ pg_etl_watermarks table creation verification failed")
                return False
                
    except Exception as e:
        print(f"   ❌ Error creating pg_etl_watermarks: {e}")
        return False

def main():
    """Main execution function."""
    success = create_local_watermarks()
    
    if success:
        print(f"\n✅ LOCAL WATERMARKS TABLE CREATED SUCCESSFULLY!")
    else:
        print(f"\n❌ Failed to create local watermarks table")
        exit(1)

if __name__ == "__main__":
    main()
