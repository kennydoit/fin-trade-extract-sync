#!/usr/bin/env python3
"""
Setup PostgreSQL database for the sync engine.
Creates the database and basic structure.
"""

import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
from src.sync_engine.config import Config

def create_database():
    """Create the PostgreSQL database if it doesn't exist."""
    
    print("🗄️  SETTING UP POSTGRESQL DATABASE")
    print("=" * 50)
    
    try:
        config = Config()
        pg_config = config.get_postgres_config()
        
        # Connect to PostgreSQL server (to 'postgres' database)
        server_config = pg_config.copy()
        server_config['database'] = 'postgres'  # Connect to default database first
        
        print(f"   🔌 Connecting to PostgreSQL server at {pg_config['host']}:{pg_config['port']}")
        
        conn = psycopg2.connect(**server_config)
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cursor = conn.cursor()
        
        # Check if database exists
        database_name = pg_config['database']
        cursor.execute("SELECT 1 FROM pg_database WHERE datname = %s", (database_name,))
        exists = cursor.fetchone()
        
        if exists:
            print(f"   ✅ Database '{database_name}' already exists")
        else:
            print(f"   📝 Creating database '{database_name}'...")
            cursor.execute(f'CREATE DATABASE "{database_name}"')
            print(f"   ✅ Database '{database_name}' created successfully")
        
        cursor.close()
        conn.close()
        
        # Now connect to the new database to set it up
        print(f"   🔌 Connecting to '{database_name}' database...")
        target_conn = psycopg2.connect(**pg_config)
        target_cursor = target_conn.cursor()
        
        # Create basic schemas
        schemas = ['raw', 'staging', 'analytics']
        for schema in schemas:
            target_cursor.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
            print(f"   📁 Created schema: {schema}")
        
        target_conn.commit()
        
        # Verify setup
        target_cursor.execute("SELECT schema_name FROM information_schema.schemata WHERE schema_name IN ('raw', 'staging', 'analytics')")
        created_schemas = [row[0] for row in target_cursor.fetchall()]
        
        print(f"   📋 Available schemas: {', '.join(created_schemas)}")
        
        target_cursor.close()
        target_conn.close()
        
        print(f"   ✅ PostgreSQL database setup completed!")
        return True
        
    except Exception as e:
        print(f"   ❌ Error setting up PostgreSQL database: {e}")
        print(f"\n💡 TROUBLESHOOTING TIPS:")
        print(f"   • Make sure PostgreSQL is running")
        print(f"   • Check connection settings in .env file")
        print(f"   • Verify user has database creation privileges")
        print(f"   • Try connecting manually: psql -h localhost -U postgres")
        return False

def test_connection():
    """Test the database connection."""
    
    print(f"\n🔍 TESTING DATABASE CONNECTION")
    print("-" * 40)
    
    try:
        config = Config()
        pg_config = config.get_postgres_config()
        
        conn = psycopg2.connect(**pg_config)
        cursor = conn.cursor()
        
        # Test basic queries
        cursor.execute("SELECT version()")
        version = cursor.fetchone()[0]
        print(f"   📋 PostgreSQL version: {version.split(',')[0]}")
        
        cursor.execute("SELECT current_database(), current_user, inet_server_addr(), inet_server_port()")
        db, user, host, port = cursor.fetchone()
        print(f"   🗄️  Database: {db}")
        print(f"   👤 User: {user}")
        print(f"   🌐 Host: {host}:{port}")
        
        cursor.execute("SELECT COUNT(*) FROM information_schema.schemata")
        schema_count = cursor.fetchone()[0]
        print(f"   📁 Schemas available: {schema_count}")
        
        cursor.close()
        conn.close()
        
        print(f"   ✅ Connection test successful!")
        return True
        
    except Exception as e:
        print(f"   ❌ Connection test failed: {e}")
        return False

def main():
    """Main setup process."""
    
    print("🚀 POSTGRESQL SETUP FOR FIN-TRADE-EXTRACT-SYNC")
    print("=" * 60)
    
    if create_database():
        if test_connection():
            print(f"\n🎉 POSTGRESQL SETUP COMPLETED SUCCESSFULLY!")
            print(f"   ✅ Database created and configured")
            print(f"   ✅ Schemas ready for sync operations")
            print(f"   🚀 Ready to run sync_balance_sheet.py!")
        else:
            print(f"\n⚠️  Database created but connection test failed")
    else:
        print(f"\n❌ Database setup failed")

if __name__ == "__main__":
    main()