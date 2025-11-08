#!/usr/bin/env python3
"""
Main CLI script for the Snowflake to PostgreSQL sync engine.

This script provides commands for:
- Setting up the PostgreSQL schema from Snowflake
- Running initial bulk data transfer
- Running incremental sync operations
- Monitoring sync health and status
"""

import click
import sys
from pathlib import Path
import logging

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from sync_engine.config import Config
from sync_engine.schema_mapper import SchemaMapper
from sync_engine.initial_transfer import InitialDataTransfer
from sync_engine.incremental_sync import IncrementalSync
from sync_engine.monitoring import SyncLogger, PerformanceMonitor, HealthChecker


def setup_logging(config: Config) -> SyncLogger:
    """Set up logging for the CLI."""
    sync_logger = SyncLogger(config)
    return sync_logger


@click.group()
@click.option('--config', '-c', help='Path to configuration file')
@click.pass_context
def cli(ctx, config):
    """Snowflake to PostgreSQL sync engine."""
    ctx.ensure_object(dict)
    
    # Initialize configuration
    ctx.obj['config'] = Config(config)
    ctx.obj['logger'] = setup_logging(ctx.obj['config'])


@cli.command()
@click.option('--tables-csv', required=True, help='Path to tables CSV file')
@click.option('--columns-csv', required=True, help='Path to columns CSV file') 
@click.option('--primary-keys-csv', help='Path to primary keys CSV file')
@click.option('--target-schema', default='raw', help='Target PostgreSQL schema name')
@click.pass_context
def setup_schema(ctx, tables_csv, columns_csv, primary_keys_csv, target_schema):
    """Set up PostgreSQL schema from Snowflake schema definition."""
    config = ctx.obj['config']
    logger = ctx.obj['logger'].get_logger()
    
    logger.info("Starting schema setup")
    
    try:
        transfer = InitialDataTransfer(config)
        transfer.setup_schema(tables_csv, columns_csv, primary_keys_csv, target_schema)
        
        logger.info(f"Schema setup completed successfully in '{target_schema}' schema")
        click.echo(f"✅ PostgreSQL schema '{target_schema}' created successfully")
        
    except Exception as e:
        logger.error(f"Schema setup failed: {e}")
        click.echo(f"❌ Schema setup failed: {e}")
        sys.exit(1)


@cli.command()
@click.option('--tables-csv', required=True, help='Path to tables CSV file')
@click.option('--columns-csv', required=True, help='Path to columns CSV file')
@click.option('--primary-keys-csv', help='Path to primary keys CSV file')
@click.option('--source-schema', default='RAW', help='Source Snowflake schema')
@click.option('--target-schema', default='raw', help='Target PostgreSQL schema')
@click.option('--tables', help='Comma-separated list of specific tables to transfer')
@click.pass_context
def initial_sync(ctx, tables_csv, columns_csv, primary_keys_csv, source_schema, target_schema, tables):
    """Run initial bulk data transfer from Snowflake to PostgreSQL."""
    config = ctx.obj['config']
    logger = ctx.obj['logger'].get_logger()
    
    logger.info("Starting initial data transfer")
    
    try:
        # Parse table list if provided
        table_names = [t.strip() for t in tables.split(',')] if tables else None
        
        transfer = InitialDataTransfer(config)
        
        # Set up schema first
        transfer.setup_schema(tables_csv, columns_csv, primary_keys_csv, target_schema)
        
        # Run data transfer
        stats = transfer.transfer_all_tables(source_schema, target_schema, table_names)
        
        # Print summary
        total_source = sum(s['source_rows'] for s in stats.values())
        total_target = sum(s['target_rows'] for s in stats.values())
        successful = sum(1 for s in stats.values() if not s['errors'])
        failed = len(stats) - successful
        
        logger.info(f"Initial sync completed: {total_source:,} -> {total_target:,} rows")
        
        click.echo(f"\n📊 Initial Sync Summary:")
        click.echo(f"   Tables processed: {len(stats)}")
        click.echo(f"   Successful: {successful}")
        click.echo(f"   Failed: {failed}")
        click.echo(f"   Rows transferred: {total_source:,} -> {total_target:,}")
        
        if failed > 0:
            click.echo(f"\n❌ {failed} tables failed to sync")
            sys.exit(1)
        else:
            click.echo(f"\n✅ All tables synced successfully")
        
    except Exception as e:
        logger.error(f"Initial sync failed: {e}")
        click.echo(f"❌ Initial sync failed: {e}")
        sys.exit(1)


@cli.command()
@click.option('--tables-csv', required=True, help='Path to tables CSV file')
@click.option('--columns-csv', required=True, help='Path to columns CSV file')
@click.option('--primary-keys-csv', help='Path to primary keys CSV file')
@click.option('--source-schema', default='RAW', help='Source Snowflake schema')
@click.option('--target-schema', default='raw', help='Target PostgreSQL schema')
@click.option('--tables', help='Comma-separated list of specific tables to sync')
@click.option('--force-full', is_flag=True, help='Force full refresh for all tables')
@click.pass_context
def incremental_sync(ctx, tables_csv, columns_csv, primary_keys_csv, source_schema, target_schema, tables, force_full):
    """Run incremental sync from Snowflake to PostgreSQL."""
    config = ctx.obj['config']
    logger = ctx.obj['logger'].get_logger()
    
    logger.info("Starting incremental sync")
    
    try:
        # Parse table list if provided
        table_names = [t.strip() for t in tables.split(',')] if tables else None
        
        sync = IncrementalSync(config)
        
        # Load schema information
        sync.schema_mapper.load_schema_from_csv(tables_csv, columns_csv, primary_keys_csv)
        
        # Run incremental sync
        if table_names and len(table_names) == 1:
            # Single table sync
            table_info = sync.schema_mapper.get_table_info(source_schema, table_names[0])
            if not table_info:
                raise ValueError(f"Table {table_names[0]} not found in schema")
            
            stats = sync.sync_table_incremental(table_info, source_schema, target_schema, force_full)
            
            click.echo(f"\n📊 Sync Results for {stats['table_name']}:")
            click.echo(f"   Type: {stats['sync_type']}")
            click.echo(f"   Status: {stats['status']}")
            click.echo(f"   Rows processed: {stats['rows_processed']:,}")
            click.echo(f"   Duration: {stats['duration_seconds']:.1f} seconds")
            
            if stats['status'] == 'failed':
                click.echo(f"   Error: {stats['error_message']}")
                sys.exit(1)
        
        else:
            # Multi-table sync
            stats = sync.sync_all_tables_incremental(source_schema, target_schema, table_names)
            
            # Print summary
            total_rows = sum(s['rows_processed'] for s in stats.values())
            successful = sum(1 for s in stats.values() if s['status'] == 'completed')
            failed = len(stats) - successful
            
            click.echo(f"\n📊 Incremental Sync Summary:")
            click.echo(f"   Tables processed: {len(stats)}")
            click.echo(f"   Successful: {successful}")
            click.echo(f"   Failed: {failed}")
            click.echo(f"   Rows processed: {total_rows:,}")
            
            if failed > 0:
                click.echo(f"\n❌ {failed} tables failed to sync")
                # Show failed tables
                failed_tables = [name for name, s in stats.items() if s['status'] == 'failed']
                for table in failed_tables:
                    click.echo(f"     - {table}: {stats[table].get('error_message', 'Unknown error')}")
                sys.exit(1)
            else:
                click.echo(f"\n✅ All tables synced successfully")
        
    except Exception as e:
        logger.error(f"Incremental sync failed: {e}")
        click.echo(f"❌ Incremental sync failed: {e}")
        sys.exit(1)


@cli.command()
@click.pass_context
def health_check(ctx):
    """Check health of sync system and database connections."""
    config = ctx.obj['config']
    logger = ctx.obj['logger'].get_logger()
    
    logger.info("Running health check")
    
    try:
        health_checker = HealthChecker(config, ctx.obj['logger'])
        health_summary = health_checker.get_health_summary()
        
        click.echo(f"\n🏥 System Health Report")
        click.echo(f"   Overall Score: {health_summary['health_score']}/100")
        click.echo(f"   Status: {health_summary['status'].upper()}")
        
        # Database connections
        click.echo(f"\n🔌 Database Connections:")
        for db, status in health_summary['connections'].items():
            icon = "✅" if status else "❌"
            click.echo(f"   {icon} {db.capitalize()}: {'OK' if status else 'Failed'}")
        
        # Table freshness
        click.echo(f"\n📋 Table Status:")
        click.echo(f"   Total tables: {health_summary['total_tables']}")
        click.echo(f"   Stale tables: {health_summary['stale_tables_count']}")
        
        if health_summary['stale_tables']:
            click.echo(f"   Stale tables: {', '.join(health_summary['stale_tables'])}")
        
        if health_summary['status'] != 'healthy':
            sys.exit(1)
        
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        click.echo(f"❌ Health check failed: {e}")
        sys.exit(1)


@cli.command()
@click.option('--tables-csv', required=True, help='Path to tables CSV file')
@click.option('--columns-csv', required=True, help='Path to columns CSV file')
@click.option('--primary-keys-csv', help='Path to primary keys CSV file')
@click.pass_context
def status(ctx, tables_csv, columns_csv, primary_keys_csv):
    """Show sync status for all tables."""
    config = ctx.obj['config']
    logger = ctx.obj['logger'].get_logger()
    
    try:
        sync = IncrementalSync(config)
        
        # Load schema to get table list
        sync.schema_mapper.load_schema_from_csv(tables_csv, columns_csv, primary_keys_csv)
        
        # Get sync status report
        status_df = sync.get_sync_status_report()
        
        if status_df.empty:
            click.echo("📋 No sync history found")
            return
        
        click.echo(f"\n📋 Sync Status Report ({len(status_df)} tables)")
        click.echo("-" * 80)
        
        for _, row in status_df.iterrows():
            status_icon = {
                'completed': '✅',
                'running': '🔄', 
                'failed': '❌',
                'pending': '⏳'
            }.get(row['sync_status'], '❓')
            
            click.echo(f"{status_icon} {row['table_name']}")
            click.echo(f"   Last sync: {row['last_sync_timestamp']}")
            click.echo(f"   Status: {row['sync_status']}")
            click.echo(f"   Rows: {row['rows_synced']:,}")
            
            if row['error_summary']:
                click.echo(f"   Error: {row['error_summary']}")
            
            click.echo()
        
    except Exception as e:
        logger.error(f"Status check failed: {e}")
        click.echo(f"❌ Status check failed: {e}")
        sys.exit(1)


if __name__ == '__main__':
    cli()