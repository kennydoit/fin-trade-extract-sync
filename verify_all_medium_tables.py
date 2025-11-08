"""
Comprehensive verification of all medium table synchronization
Provides complete status overview of 6 medium tables from financial data ecosystem
"""

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), 'src'))

from src.sync_engine.config import Config
from src.sync_engine.database import SnowflakeConnection, PostgreSQLConnection

def verify_table_sync(table_name):
    """Verify synchronization between Snowflake and PostgreSQL for a specific table"""
    try:
        config = Config()
        snowflake_conn = SnowflakeConnection(config)
        postgres_conn = PostgreSQLConnection(config)
        
        # Get Snowflake count
        sf_query = f"SELECT COUNT(*) FROM {table_name}"
        sf_result = snowflake_conn.execute_query(sf_query)
        sf_count = sf_result.iloc[0, 0] if not sf_result.empty else 0
        
        # Get PostgreSQL count (check if table exists in raw schema)
        table_exists = postgres_conn.table_exists('raw', table_name)
        if table_exists:
            pg_count = postgres_conn.get_table_count('raw', table_name)
        else:
            pg_count = 0
        
        # Calculate sync percentage
        sync_percentage = (pg_count / sf_count * 100) if sf_count > 0 else 0
        
        return {
            'table': table_name,
            'snowflake_count': sf_count,
            'postgres_count': pg_count,
            'sync_percentage': sync_percentage,
            'status': '✅ Complete' if sync_percentage >= 99.9 else '⚠️ Partial' if pg_count > 0 else '❌ Missing'
        }
        
    except Exception as e:
        return {
            'table': table_name,
            'snowflake_count': 0,
            'postgres_count': 0,
            'sync_percentage': 0,
            'status': f'❌ Error: {str(e)[:50]}'
        }

def main():
    """Verify all 6 medium tables synchronization status"""
    
    print("🔍 MEDIUM TABLES SYNCHRONIZATION VERIFICATION")
    print("=" * 60)
    
    # Define all 6 medium tables
    medium_tables = [
        'fred_commodities',
        'etf_profile', 
        'etl_watermarks',
        'company_overview',
        'economic_indicators',
        'insider_transactions'
    ]
    
    verification_results = []
    total_snowflake = 0
    total_postgres = 0
    successful_tables = 0
    
    # Verify each table
    for table in medium_tables:
        print(f"📊 Verifying {table}...")
        result = verify_table_sync(table)
        verification_results.append(result)
        
        if '✅ Complete' in result['status']:
            successful_tables += 1
        
        total_snowflake += result['snowflake_count']
        total_postgres += result['postgres_count']
    
    print("\n📋 VERIFICATION SUMMARY")
    print("=" * 60)
    
    # Print detailed results
    for result in verification_results:
        status_icon = result['status'][:2]
        print(f"{status_icon} {result['table']:20} | SF: {result['snowflake_count']:>10,} | PG: {result['postgres_count']:>10,} | {result['sync_percentage']:>5.1f}%")
    
    print("-" * 60)
    overall_percent = (total_postgres/total_snowflake*100) if total_snowflake > 0 else 0
    print(f"📈 TOTAL RECORDS         | SF: {total_snowflake:>10,} | PG: {total_postgres:>10,} | {overall_percent:>5.1f}%")
    
    # Success metrics
    overall_sync_rate = (total_postgres / total_snowflake * 100) if total_snowflake > 0 else 0
    
    print(f"\n🎯 SYNCHRONIZATION METRICS")
    print("=" * 60)
    print(f"✅ Successful tables: {successful_tables}/6 ({successful_tables/6*100:.1f}%)")
    print(f"📊 Overall sync rate: {overall_sync_rate:.1f}%")
    print(f"📦 Total records synced: {total_postgres:,}")
    
    # Identify remaining work
    failed_tables = [r['table'] for r in verification_results if not '✅ Complete' in r['status']]
    if failed_tables:
        print(f"\n⚠️  REMAINING WORK")
        print("=" * 60)
        for table in failed_tables:
            result = next(r for r in verification_results if r['table'] == table)
            missing_records = result['snowflake_count'] - result['postgres_count']
            print(f"• {table}: {missing_records:,} records to sync")
    else:
        print(f"\n🎉 ALL MEDIUM TABLES SUCCESSFULLY SYNCHRONIZED!")
        print("Ready to proceed to large tables (earnings_call_transcript, time_series_daily_adjusted)")

if __name__ == "__main__":
    main()