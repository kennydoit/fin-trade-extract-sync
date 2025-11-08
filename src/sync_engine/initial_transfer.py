"""Initial data transfer module for bulk sync from Snowflake to PostgreSQL."""

import logging
from typing import List, Optional, Dict
import pandas as pd
from concurrent.futures import ThreadPoolExecutor, as_completed
import time

from .config import Config
from .database import SnowflakeConnection, PostgreSQLConnection
from .schema_mapper import SchemaMapper, TableInfo

logger = logging.getLogger(__name__)


class InitialDataTransfer:
    """Handles initial bulk data transfer from Snowflake to PostgreSQL."""
    
    def __init__(self, config: Config):
        """Initialize the data transfer manager.
        
        Args:
            config: Configuration object
        """
        self.config = config
        self.sf_conn = SnowflakeConnection(config)
        self.pg_conn = PostgreSQLConnection(config)
        self.schema_mapper = SchemaMapper()
        self.sync_config = config.get_sync_config()
    
    def setup_schema(self, tables_csv: str, columns_csv: str, 
                    primary_keys_csv: Optional[str] = None,
                    target_schema: str = 'raw') -> None:
        """Set up PostgreSQL schema from Snowflake schema definition.
        
        Args:
            tables_csv: Path to tables CSV file
            columns_csv: Path to columns CSV file
            primary_keys_csv: Path to primary keys CSV file (optional)
            target_schema: Target PostgreSQL schema name
        """
        logger.info("Setting up PostgreSQL schema from Snowflake definition")
        
        # Load schema information from CSV files
        self.schema_mapper.load_schema_from_csv(tables_csv, columns_csv, primary_keys_csv)
        
        # Create target schema
        self.pg_conn.create_schema(target_schema)
        
        # Generate and execute DDL for all tables
        tables = self.schema_mapper.get_all_tables()
        logger.info(f"Creating {len(tables)} tables in schema '{target_schema}'")
        
        for table_info in tables:
            logger.info(f"Creating table {target_schema}.{table_info.table_name.lower()}")
            ddl = self.schema_mapper.generate_postgres_ddl(table_info, target_schema)
            
            try:
                self.pg_conn.execute_ddl(ddl)
                logger.info(f"Successfully created table {target_schema}.{table_info.table_name.lower()}")
            except Exception as e:
                logger.error(f"Failed to create table {table_info.table_name}: {e}")
                raise
        
        logger.info("Schema setup completed successfully")
    
    def transfer_table(self, table_info: TableInfo, source_schema: str = 'RAW', 
                      target_schema: str = 'raw', batch_size: Optional[int] = None) -> Dict[str, int]:
        """Transfer data for a single table.
        
        Args:
            table_info: Table information
            source_schema: Source Snowflake schema
            target_schema: Target PostgreSQL schema
            batch_size: Batch size for transfer (uses config default if None)
            
        Returns:
            Dictionary with transfer statistics
        """
        if batch_size is None:
            batch_size = self.sync_config['batch_size']
        
        table_name = table_info.table_name
        target_table = table_name.lower()
        
        logger.info(f"Starting transfer for table {table_name} ({table_info.row_count:,} rows)")
        start_time = time.time()
        
        stats = {
            'source_rows': 0,
            'target_rows': 0,
            'batches_processed': 0,
            'transfer_time_seconds': 0,
            'errors': []
        }
        
        try:
            # Get source row count
            source_count = self.sf_conn.get_table_count(source_schema, table_name)
            stats['source_rows'] = source_count
            
            if source_count == 0:
                logger.warning(f"Table {table_name} is empty, skipping transfer")
                return stats
            
            # Determine order by column for consistent pagination
            order_by = self._get_order_by_column(table_info)
            
            # Process in batches
            offset = 0
            total_transferred = 0
            
            while offset < source_count:
                logger.info(f"Processing batch {stats['batches_processed'] + 1} "
                          f"(rows {offset + 1}-{min(offset + batch_size, source_count)})")
                
                try:
                    # Export batch from Snowflake
                    df = self.sf_conn.export_table_batch(
                        source_schema, table_name, offset, batch_size, order_by
                    )
                    
                    if df.empty:
                        logger.warning(f"Empty batch returned for {table_name} at offset {offset}")
                        break
                    
                    # Convert column names to lowercase for PostgreSQL
                    df.columns = df.columns.str.lower()
                    
                    # Handle data type conversions
                    df = self._convert_data_types(df, table_info)
                    
                    # Insert into PostgreSQL
                    self.pg_conn.bulk_insert_dataframe(
                        df, target_schema, target_table, 'append'
                    )
                    
                    total_transferred += len(df)
                    stats['batches_processed'] += 1
                    offset += batch_size
                    
                    logger.info(f"Transferred {total_transferred:,}/{source_count:,} rows "
                              f"({total_transferred/source_count*100:.1f}%)")
                    
                except Exception as e:
                    error_msg = f"Error in batch {stats['batches_processed'] + 1}: {e}"
                    logger.error(error_msg)
                    stats['errors'].append(error_msg)
                    
                    # Decide whether to continue or fail
                    if len(stats['errors']) >= self.sync_config['max_retries']:
                        raise Exception(f"Too many batch errors for table {table_name}")
                    
                    offset += batch_size  # Skip this batch and continue
            
            # Verify final count
            target_count = self.pg_conn.get_table_count(target_schema, target_table)
            stats['target_rows'] = target_count
            
            stats['transfer_time_seconds'] = time.time() - start_time
            
            logger.info(f"Completed transfer for {table_name}: "
                       f"{stats['source_rows']:,} -> {stats['target_rows']:,} rows "
                       f"in {stats['transfer_time_seconds']:.1f}s")
            
            # Vacuum table for performance
            if self.sync_config.get('vacuum_after_sync', True):
                self.pg_conn.vacuum_table(target_schema, target_table)
            
            return stats
            
        except Exception as e:
            logger.error(f"Failed to transfer table {table_name}: {e}")
            stats['errors'].append(str(e))
            raise
    
    def transfer_all_tables(self, source_schema: str = 'RAW', target_schema: str = 'raw',
                           table_names: Optional[List[str]] = None) -> Dict[str, Dict[str, int]]:
        """Transfer data for all tables.
        
        Args:
            source_schema: Source Snowflake schema
            target_schema: Target PostgreSQL schema  
            table_names: Specific table names to transfer (None for all)
            
        Returns:
            Dictionary with transfer statistics for each table
        """
        logger.info("Starting bulk data transfer from Snowflake to PostgreSQL")
        
        # Get tables to transfer
        if table_names:
            tables = [self.schema_mapper.get_table_info(source_schema, name) 
                     for name in table_names]
            tables = [t for t in tables if t is not None]
        else:
            tables = self.schema_mapper.get_all_tables()
        
        # Filter out excluded tables
        excluded = self.sync_config.get('exclude_tables', [])
        tables = [t for t in tables if t.table_name not in excluded]
        
        # Sort tables by size (smallest first for faster feedback)
        tables = sorted(tables, key=lambda t: t.row_count)
        
        logger.info(f"Transferring {len(tables)} tables")
        
        all_stats = {}
        
        # Check if parallel processing is enabled
        if self.sync_config.get('enable_parallel_sync', True):
            max_workers = min(
                self.sync_config.get('max_parallel_tables', 4),
                len(tables)
            )
            all_stats = self._transfer_tables_parallel(
                tables, source_schema, target_schema, max_workers
            )
        else:
            all_stats = self._transfer_tables_sequential(
                tables, source_schema, target_schema
            )
        
        # Log summary
        total_source_rows = sum(stats['source_rows'] for stats in all_stats.values())
        total_target_rows = sum(stats['target_rows'] for stats in all_stats.values())
        total_errors = sum(len(stats['errors']) for stats in all_stats.values())
        
        logger.info(f"Bulk transfer completed: {total_source_rows:,} -> {total_target_rows:,} rows")
        if total_errors > 0:
            logger.warning(f"Transfer completed with {total_errors} errors")
        
        return all_stats
    
    def _transfer_tables_sequential(self, tables: List[TableInfo], source_schema: str, 
                                  target_schema: str) -> Dict[str, Dict[str, int]]:
        """Transfer tables sequentially."""
        all_stats = {}
        
        for i, table_info in enumerate(tables, 1):
            logger.info(f"Processing table {i}/{len(tables)}: {table_info.table_name}")
            
            try:
                stats = self.transfer_table(table_info, source_schema, target_schema)
                all_stats[table_info.table_name] = stats
            except Exception as e:
                logger.error(f"Failed to transfer table {table_info.table_name}: {e}")
                all_stats[table_info.table_name] = {
                    'source_rows': 0, 'target_rows': 0, 'batches_processed': 0,
                    'transfer_time_seconds': 0, 'errors': [str(e)]
                }
        
        return all_stats
    
    def _transfer_tables_parallel(self, tables: List[TableInfo], source_schema: str,
                                target_schema: str, max_workers: int) -> Dict[str, Dict[str, int]]:
        """Transfer tables in parallel."""
        all_stats = {}
        
        # Separate large and small tables
        large_tables = [t for t in tables if t.row_count > 1000000]  # 1M+ rows
        small_tables = [t for t in tables if t.row_count <= 1000000]
        
        # Transfer large tables first (sequentially to avoid resource conflicts)
        for table_info in large_tables:
            logger.info(f"Processing large table: {table_info.table_name} "
                       f"({table_info.row_count:,} rows)")
            try:
                stats = self.transfer_table(table_info, source_schema, target_schema)
                all_stats[table_info.table_name] = stats
            except Exception as e:
                logger.error(f"Failed to transfer large table {table_info.table_name}: {e}")
                all_stats[table_info.table_name] = {
                    'source_rows': 0, 'target_rows': 0, 'batches_processed': 0,
                    'transfer_time_seconds': 0, 'errors': [str(e)]
                }
        
        # Transfer smaller tables in parallel
        if small_tables:
            logger.info(f"Processing {len(small_tables)} smaller tables in parallel "
                       f"(max {max_workers} workers)")
            
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                future_to_table = {
                    executor.submit(
                        self.transfer_table, table_info, source_schema, target_schema
                    ): table_info for table_info in small_tables
                }
                
                for future in as_completed(future_to_table):
                    table_info = future_to_table[future]
                    try:
                        stats = future.result()
                        all_stats[table_info.table_name] = stats
                    except Exception as e:
                        logger.error(f"Failed to transfer table {table_info.table_name}: {e}")
                        all_stats[table_info.table_name] = {
                            'source_rows': 0, 'target_rows': 0, 'batches_processed': 0,
                            'transfer_time_seconds': 0, 'errors': [str(e)]
                        }
        
        return all_stats
    
    def _get_order_by_column(self, table_info: TableInfo) -> Optional[str]:
        """Get appropriate ORDER BY column for consistent pagination.
        
        Args:
            table_info: Table information
            
        Returns:
            Column name to order by, or None
        """
        # Prefer primary key columns
        if table_info.primary_key:
            return ", ".join(table_info.primary_key)
        
        # Look for common sortable columns
        for col in table_info.columns:
            col_name_lower = col.name.lower()
            if col_name_lower in ['load_date', 'created_at', 'updated_at']:
                return col.name
            elif col.data_type.upper() in ['DATE', 'TIMESTAMP', 'TIMESTAMP_NTZ']:
                return col.name
        
        # Fallback to first column
        if table_info.columns:
            return table_info.columns[0].name
        
        return None
    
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
                    df[col_name] = df[col_name].astype(str)
                
                # Handle boolean conversion
                elif col_info.data_type.upper() == 'BOOLEAN':
                    df[col_name] = df[col_name].astype(bool)
                
                # Handle timestamp conversion
                elif col_info.data_type.upper() in ['TIMESTAMP_NTZ', 'TIMESTAMP_LTZ', 'TIMESTAMP_TZ']:
                    df[col_name] = pd.to_datetime(df[col_name], errors='coerce')
                
                # Handle date conversion
                elif col_info.data_type.upper() == 'DATE':
                    df[col_name] = pd.to_datetime(df[col_name], errors='coerce').dt.date
        
        return df