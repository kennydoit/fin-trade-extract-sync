#!/usr/bin/env python3
"""
Quick connection test and data preview for DBeaver setup verification.
"""

import psycopg2
from src.sync_engine.config import Config

def test_postgresql_connection():
    """Test the PostgreSQL connection and show sample data."""
    
    print("🔗 TESTING POSTGRESQL CONNECTION FOR DBEAVER")
    print("=" * 60)
    
    try:
        config = Config()
        pg_config = config.get_postgres_config()
        
        print(f"📋 Connection Details:")
        print(f"   Host: {pg_config['host']}")
        print(f"   Port: {pg_config['port']}")
        print(f"   Database: {pg_config['database']}")
        print(f"   User: {pg_config['user']}")
        print(f"   Password: {'*' * len(pg_config['password'])}")
        
        # Test connection
        conn = psycopg2.connect(**pg_config)
        cursor = conn.cursor()
        
        print(f"\n✅ CONNECTION SUCCESSFUL!")
        
        # Basic database info
        cursor.execute("SELECT version()")
        version = cursor.fetchone()[0]
        print(f"📋 PostgreSQL Version: {version.split(',')[0]}")
        
        # Check our synced table
        cursor.execute("SELECT COUNT(*) FROM raw.balance_sheet")
        record_count = cursor.fetchone()[0]
        print(f"📊 Balance Sheet Records: {record_count:,}")
        
        # Sample data preview
        print(f"\n📋 SAMPLE DATA (First 3 Records):")
        print("-" * 80)
        
        cursor.execute("""
            SELECT 
                symbol,
                fiscal_date_ending,
                period_type,
                total_assets,
                reported_currency,
                load_date
            FROM raw.balance_sheet 
            ORDER BY load_date DESC, symbol
            LIMIT 3
        """)
        
        results = cursor.fetchall()
        
        # Print header
        print(f"{'Symbol':<8} {'Date':<12} {'Period':<10} {'Total Assets':<15} {'Currency':<8} {'Load Date':<20}")
        print("-" * 80)
        
        # Print data
        for row in results:
            symbol, date, period, assets, currency, load_date = row
            assets_str = f"${assets:,.0f}" if assets else "N/A"
            currency_str = currency or "N/A"
            print(f"{symbol:<8} {date} {period:<10} {assets_str:<15} {currency_str:<8} {load_date}")
        
        # Recent data check
        cursor.execute("""
            SELECT 
                COUNT(DISTINCT symbol) as companies,
                COUNT(*) as records
            FROM raw.balance_sheet 
            WHERE fiscal_date_ending >= '2025-01-01'
        """)
        
        companies_2025, records_2025 = cursor.fetchone()
        
        print(f"\n📈 2025 DATA:")
        print(f"   Companies: {companies_2025:,}")
        print(f"   Records: {records_2025:,}")
        
        # Top companies by assets
        cursor.execute("""
            SELECT 
                symbol,
                MAX(total_assets) as max_assets
            FROM raw.balance_sheet 
            WHERE total_assets IS NOT NULL
                AND fiscal_date_ending >= '2024-01-01'
            GROUP BY symbol
            ORDER BY max_assets DESC
            LIMIT 5
        """)
        
        top_companies = cursor.fetchall()
        
        print(f"\n🏆 TOP 5 COMPANIES BY ASSETS (2024+):")
        print("-" * 40)
        for symbol, assets in top_companies:
            print(f"   {symbol}: ${assets:,.0f}")
        
        cursor.close()
        conn.close()
        
        print(f"\n🎉 READY FOR DBEAVER CONNECTION!")
        print(f"   ✅ Database accessible")
        print(f"   ✅ Data successfully synced")
        print(f"   ✅ {record_count:,} records available")
        print(f"   🚀 Use the connection details above in DBeaver")
        
        return True
        
    except Exception as e:
        print(f"\n❌ CONNECTION FAILED: {e}")
        print(f"\n🔧 TROUBLESHOOTING:")
        print(f"   1. Make sure PostgreSQL is running")
        print(f"   2. Check if database exists: fin_trade_extract_sync")
        print(f"   3. Verify connection settings in .env file")
        print(f"   4. Run setup_postgresql.py if needed")
        
        return False

def show_dbeaver_steps():
    """Show step-by-step DBeaver connection instructions."""
    
    config = Config()
    pg_config = config.get_postgres_config()
    
    print(f"\n📋 DBEAVER CONNECTION STEPS:")
    print("=" * 60)
    print(f"1️⃣ Open DBeaver")
    print(f"2️⃣ Click 'New Database Connection' (+)")
    print(f"3️⃣ Select 'PostgreSQL'")
    print(f"4️⃣ Enter connection details:")
    print(f"   • Host: {pg_config['host']}")
    print(f"   • Port: {pg_config['port']}")
    print(f"   • Database: {pg_config['database']}")
    print(f"   • Username: {pg_config['user']}")
    print(f"   • Password: {pg_config['password']}")
    print(f"5️⃣ Click 'Test Connection'")
    print(f"6️⃣ Download driver if prompted")
    print(f"7️⃣ Click 'Finish'")
    print(f"8️⃣ Navigate to: {pg_config['database']} → Schemas → raw → Tables → balance_sheet")

if __name__ == "__main__":
    success = test_postgresql_connection()
    if success:
        show_dbeaver_steps()
    else:
        print(f"\n❌ Fix connection issues before using DBeaver")