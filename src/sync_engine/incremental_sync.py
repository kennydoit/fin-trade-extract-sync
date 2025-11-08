"""Incremental synchronization module for ongoing updates from Snowflake to PostgreSQL."""

import logging
from typing import List, Optional, Dict, Any
import pandas as pd
from datetime import datetime, timedelta
import json

from .config import Config
from .database import SnowflakeConnection, PostgreSQLConnection
from .schema_mapper import SchemaMapper, TableInfo

logger = logging.getLogger(__name__)


class IncrementalSync:
    """Handles incremental synchronization from Snowflake to PostgreSQL."""
    
    def __init__(self, config: Config):
        """Initialize the incremental sync manager.
        
        Args:
            config: Configuration object
        """
        self.config = config
        self.sf_conn = SnowflakeConnection(config)
        self.pg_conn = PostgreSQLConnection(config)
        self.schema_mapper = SchemaMapper()
        self.sync_config = config.get_sync_config()
        
        # Create sync tracking table
        self._ensure_sync_tracking_table()
    
    def _ensure_sync_tracking_table(self) -> None:
        """Create sync tracking table if it doesn't exist."""
        ddl = """
        CREATE TABLE IF NOT EXISTS sync_tracking (
            table_name VARCHAR(255) PRIMARY KEY,
            last_sync_timestamp TIMESTAMP WITH TIME ZONE,
            last_sync_date DATE,
            rows_synced BIGINT DEFAULT 0,
            sync_status VARCHAR(50) DEFAULT 'pending',
            error_message TEXT,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
        );
        
        CREATE INDEX IF NOT EXISTS idx_sync_tracking_status ON sync_tracking (sync_status);
        CREATE INDEX IF NOT EXISTS idx_sync_tracking_updated ON sync_tracking (updated_at);
        """
        
        try:
            self.pg_conn.execute_ddl(ddl)
            logger.info("Sync tracking table created/verified")
        except Exception as e:
            logger.error(f"Failed to create sync tracking table: {e}")
            raise
    
    def get_last_sync_info(self, table_name: str) -> Optional[Dict[str, Any]]:
        """Get last sync information for a table.
        
        Args:
            table_name: Name of the table
            
        Returns:
            Dictionary with last sync info, or None if no previous sync
        """
        query = """
        SELECT table_name, last_sync_timestamp, last_sync_date, 
               rows_synced, sync_status, error_message
        FROM sync_tracking 
        WHERE table_name = %s
        """
        
        with self.pg_conn.get_connection() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute(query, (table_name,))
                result = cursor.fetchone()
                
                if result:
                    return {
                        'table_name': result[0],
                        'last_sync_timestamp': result[1],
                        'last_sync_date': result[2],
                        'rows_synced': result[3],
                        'sync_status': result[4],
                        'error_message': result[5]
                    }
                return None
            finally:
                cursor.close()
    
    def update_sync_tracking(self, table_name: str, rows_synced: int, 
                           status: str = 'completed', error_message: Optional[str] = None,
                           sync_timestamp: Optional[datetime] = None) -> None:
        """Update sync tracking information.
        
        Args:
            table_name: Name of the table
            rows_synced: Number of rows synced
            status: Sync status ('pending', 'running', 'completed', 'failed')
            error_message: Error message if sync failed
            sync_timestamp: Timestamp of the sync (uses current time if None)
        """
        if sync_timestamp is None:
            sync_timestamp = datetime.utcnow()
        
        upsert_query = """
        INSERT INTO sync_tracking 
            (table_name, last_sync_timestamp, last_sync_date, rows_synced, 
             sync_status, error_message, updated_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (table_name) 
        DO UPDATE SET
            last_sync_timestamp = EXCLUDED.last_sync_timestamp,
            last_sync_date = EXCLUDED.last_sync_date,
            rows_synced = EXCLUDED.rows_synced,
            sync_status = EXCLUDED.sync_status,
            error_message = EXCLUDED.error_message,
            updated_at = EXCLUDED.updated_at
        """
        
        with self.pg_conn.get_connection() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute(upsert_query, (
                    table_name, sync_timestamp, sync_timestamp.date(),
                    rows_synced, status, error_message, sync_timestamp
                ))
                conn.commit()
            except Exception as e:
                conn.rollback()
                logger.error(f"Failed to update sync tracking for {table_name}: {e}")
                raise
            finally:
                cursor.close()
    
    def get_incremental_data(self, table_info: TableInfo, source_schema: str = 'RAW',
                           since_timestamp: Optional[str] = None) -> pd.DataFrame:
        """Get incremental data from Snowflake since last sync.
        
        Args:
            table_info: Table information
            source_schema: Source Snowflake schema
            since_timestamp: Timestamp to sync from (ISO format)
            
        Returns:
            DataFrame with incremental data
        """
        table_name = table_info.table_name
        
        # Find timestamp column for incremental sync
        timestamp_col = self._get_timestamp_column(table_info)
        if not timestamp_col:
            logger.warning(f"No timestamp column found for {table_name}, using full refresh")
            return self._get_full_table_data(table_info, source_schema)
        
        # Build incremental query
        query = f"SELECT * FROM {source_schema}.{table_name}"
        
        if since_timestamp:
            query += f" WHERE {timestamp_col} > '{since_timestamp}'"
        
        # Add ordering for consistent results
        order_by = self._get_order_by_column(table_info)
        if order_by:
            query += f" ORDER BY {order_by}"
        
        logger.info(f"Fetching incremental data for {table_name} since {since_timestamp}")
        
        try:
            df = self.sf_conn.execute_query(query)
            logger.info(f"Found {len(df)} new/updated rows for {table_name}")
            return df
        except Exception as e:
            logger.error(f"Failed to fetch incremental data for {table_name}: {e}")
            raise
    
    def sync_table_incremental(self, table_info: TableInfo, source_schema: str = 'RAW',
                             target_schema: str = 'raw', force_full: bool = False) -> Dict[str, Any]:
        """Sync a single table incrementally.
        
        Args:
            table_info: Table information
            source_schema: Source Snowflake schema
            target_schema: Target PostgreSQL schema
            force_full: Force full refresh instead of incremental
            
        Returns:
            Dictionary with sync statistics
        """
        table_name = table_info.table_name
        target_table = table_name.lower()
        
        logger.info(f"Starting incremental sync for table {table_name}")
        
        # Update status to running
        self.update_sync_tracking(table_name, 0, 'running')
        
        stats = {
            'table_name': table_name,
            'sync_type': 'incremental',
            'rows_processed': 0,
            'rows_inserted': 0,
            'rows_updated': 0,
            'start_time': datetime.utcnow(),
            'end_time': None,
            'duration_seconds': 0,
            'status': 'running',
            'error_message': None
        }
        
        try:
            # Check if target table exists
            if not self.pg_conn.table_exists(target_schema, target_table):
                logger.warning(f"Target table {target_schema}.{target_table} doesn't exist, "
                             "running initial transfer first")
                raise Exception(f"Target table {target_schema}.{target_table} not found")
            
            # Determine sync strategy
            last_sync_info = self.get_last_sync_info(table_name)
            
            # Check if table is configured for full refresh
            full_sync_tables = self.sync_config.get('full_sync_tables', [])
            if table_name in full_sync_tables or force_full:
                stats['sync_type'] = 'full'
                df = self._get_full_table_data(table_info, source_schema)
                since_timestamp = None
            else:
                # Get data since last sync
                since_timestamp = None
                if last_sync_info and last_sync_info['last_sync_timestamp']:
                    since_timestamp = last_sync_info['last_sync_timestamp'].isoformat()
                
                df = self.get_incremental_data(table_info, source_schema, since_timestamp)
            
            if df.empty:
                logger.info(f"No new data found for {table_name}")
                stats['status'] = 'completed'
                self.update_sync_tracking(table_name, 0, 'completed')
                return stats
            
            # Convert column names to lowercase
            df.columns = df.columns.str.lower()
            
            # Convert data types
            df = self._convert_data_types(df, table_info)
            
            stats['rows_processed'] = len(df)
            
            # Perform upsert or replace based on sync type
            if stats['sync_type'] == 'full':
                # Full refresh - truncate and insert
                self._truncate_and_insert(df, target_schema, target_table)
                stats['rows_inserted'] = len(df)
            else:
                # Incremental - upsert data
                if table_info.primary_key:
                    pk_columns = [col.lower() for col in table_info.primary_key]
                    self.pg_conn.upsert_dataframe(df, target_schema, target_table, pk_columns)
                    stats['rows_updated'] = len(df)  # Could be inserts or updates
                else:
                    # No primary key - append only
                    self.pg_conn.bulk_insert_dataframe(df, target_schema, target_table, 'append')
                    stats['rows_inserted'] = len(df)
            
            # Vacuum table if configured
            if self.sync_config.get('vacuum_after_sync', True):
                self.pg_conn.vacuum_table(target_schema, target_table)
            
            stats['status'] = 'completed'
            stats['end_time'] = datetime.utcnow()
            stats['duration_seconds'] = (stats['end_time'] - stats['start_time']).total_seconds()
            
            # Update sync tracking
            self.update_sync_tracking(
                table_name, stats['rows_processed'], 'completed',
                sync_timestamp=stats['end_time']
            )
            
            logger.info(f"Completed incremental sync for {table_name}: "
                       f"{stats['rows_processed']} rows processed in "
                       f"{stats['duration_seconds']:.1f} seconds")
            
            return stats
            
        except Exception as e:
            error_msg = f"Failed to sync table {table_name}: {e}"
            logger.error(error_msg)
            
            stats['status'] = 'failed'
            stats['error_message'] = str(e)
            stats['end_time'] = datetime.utcnow()
            stats['duration_seconds'] = (stats['end_time'] - stats['start_time']).total_seconds()
            
            self.update_sync_tracking(table_name, 0, 'failed', str(e))
            
            raise
    
    def sync_all_tables_incremental(self, source_schema: str = 'RAW', 
                                  target_schema: str = 'raw',
                                  table_names: Optional[List[str]] = None) -> Dict[str, Dict[str, Any]]:
        """Sync all tables incrementally.
        
        Args:
            source_schema: Source Snowflake schema
            target_schema: Target PostgreSQL schema
            table_names: Specific table names to sync (None for all)
            
        Returns:
            Dictionary with sync statistics for each table
        """
        logger.info("Starting incremental sync for all tables")
        
        # Get tables to sync
        if table_names:
            tables = [self.schema_mapper.get_table_info(source_schema, name) 
                     for name in table_names]
            tables = [t for t in tables if t is not None]
        else:
            tables = self.schema_mapper.get_all_tables()
        
        # Filter out excluded tables
        excluded = self.sync_config.get('exclude_tables', [])
        tables = [t for t in tables if t.table_name not in excluded]
        
        logger.info(f"Syncing {len(tables)} tables incrementally")
        
        all_stats = {}
        total_rows = 0
        successful_tables = 0
        failed_tables = 0
        
        for i, table_info in enumerate(tables, 1):
            logger.info(f"Processing table {i}/{len(tables)}: {table_info.table_name}")
            
            try:
                stats = self.sync_table_incremental(table_info, source_schema, target_schema)
                all_stats[table_info.table_name] = stats
                total_rows += stats['rows_processed']
                successful_tables += 1
                
            except Exception as e:
                logger.error(f"Failed to sync table {table_info.table_name}: {e}")
                all_stats[table_info.table_name] = {
                    'table_name': table_info.table_name,
                    'sync_type': 'incremental',
                    'status': 'failed',
                    'error_message': str(e),
                    'rows_processed': 0
                }
                failed_tables += 1
        
        # Log summary
        logger.info(f"Incremental sync completed: {successful_tables} successful, "
                   f"{failed_tables} failed, {total_rows:,} total rows processed")
        
        return all_stats
    
    def _get_timestamp_column(self, table_info: TableInfo) -> Optional[str]:
        """Find the best timestamp column for incremental sync.
        
        Args:
            table_info: Table information
            
        Returns:
            Column name to use for incremental sync, or None
        """
        # Look for common timestamp columns in priority order
        priority_columns = ['load_date', 'updated_at', 'created_at', 'last_modified']
        
        for priority_col in priority_columns:
            for col in table_info.columns:
                if col.name.lower() == priority_col.lower():
                    return col.name
        
        # Look for any timestamp column
        for col in table_info.columns:
            if col.data_type.upper() in ['DATE', 'TIMESTAMP', 'TIMESTAMP_NTZ', 'TIMESTAMP_LTZ', 'TIMESTAMP_TZ']:
                return col.name
        
        return None
    
    def _get_order_by_column(self, table_info: TableInfo) -> Optional[str]:
        """Get appropriate ORDER BY column for consistent results."""
        # Use timestamp column if available
        timestamp_col = self._get_timestamp_column(table_info)
        if timestamp_col:
            return timestamp_col
        
        # Use primary key
        if table_info.primary_key:
            return ", ".join(table_info.primary_key)
        
        return None
    
    def _get_full_table_data(self, table_info: TableInfo, source_schema: str) -> pd.DataFrame:
        """Get full table data from Snowflake.
        
        Args:
            table_info: Table information
            source_schema: Source schema name
            
        Returns:
            DataFrame with full table data
        """
        query = f"SELECT * FROM {source_schema}.{table_info.table_name}"
        
        # Add ordering if possible
        order_by = self._get_order_by_column(table_info)
        if order_by:
            query += f" ORDER BY {order_by}"
        
        return self.sf_conn.execute_query(query)
    
    def _truncate_and_insert(self, df: pd.DataFrame, target_schema: str, target_table: str) -> None:
        """Truncate table and insert new data.
        
        Args:
            df: DataFrame to insert
            target_schema: Target schema name
            target_table: Target table name
        """
        logger.info(f"Performing full refresh for {target_schema}.{target_table}")
        
        # Truncate table
        truncate_sql = f"TRUNCATE TABLE {target_schema}.{target_table}"
        self.pg_conn.execute_ddl(truncate_sql)
        
        # Insert new data
        self.pg_conn.bulk_insert_dataframe(df, target_schema, target_table, 'append')
    
    def _convert_data_types(self, df: pd.DataFrame, table_info: TableInfo) -> pd.DataFrame:
        """Convert data types for PostgreSQL compatibility.
        
        Args:
            df: DataFrame to convert
            table_info: Table schema information
            
        Returns:
            DataFrame with converted data types
        """
        df = df.copy()
        
        # Create column mapping (case insensitive)
        col_mapping = {col.name.lower(): col for col in table_info.columns}
        
        for col_name in df.columns:
            if col_name in col_mapping:
                col_info = col_mapping[col_name]
                
                # Handle VARIANT/ARRAY types - convert to JSON strings
                if col_info.data_type.upper() in ['VARIANT', 'ARRAY', 'OBJECT']:
                    df[col_name] = df[col_name].apply(
                        lambda x: json.dumps(x) if x is not None and not pd.isna(x) else None
                    )
                
                # Handle boolean conversion
                elif col_info.data_type.upper() == 'BOOLEAN':
                    df[col_name] = df[col_name].astype('boolean')
                
                # Handle timestamp conversion
                elif col_info.data_type.upper() in ['TIMESTAMP_NTZ', 'TIMESTAMP_LTZ', 'TIMESTAMP_TZ']:
                    df[col_name] = pd.to_datetime(df[col_name], errors='coerce')
                
                # Handle date conversion
                elif col_info.data_type.upper() == 'DATE':
                    df[col_name] = pd.to_datetime(df[col_name], errors='coerce').dt.date
        
        return df
    
    def get_sync_status_report(self) -> pd.DataFrame:
        """Get a status report of all table syncs.
        
        Returns:
            DataFrame with sync status for all tables
        """
        query = """
        SELECT 
            table_name,
            last_sync_timestamp,
            last_sync_date,
            rows_synced,
            sync_status,
            CASE 
                WHEN error_message IS NOT NULL THEN LEFT(error_message, 100)
                ELSE NULL 
            END as error_summary,
            updated_at
        FROM sync_tracking
        ORDER BY updated_at DESC
        """
        
        with self.pg_conn.get_connection() as conn:
            return pd.read_sql(query, conn)