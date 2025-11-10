"""Database connection managers for Snowflake and PostgreSQL."""

import logging
from contextlib import contextmanager
from typing import Dict, Any, Optional, Generator
import pandas as pd
import snowflake.connector
import psycopg2
from psycopg2.extras import execute_values
from sqlalchemy import create_engine
from cryptography.hazmat.primitives import serialization
import base64
from pathlib import Path
from .config import Config

logger = logging.getLogger(__name__)


class SnowflakeConnection:
    """Manages Snowflake database connections."""
    
    def __init__(self, config: Config):
        """Initialize Snowflake connection manager.
        
        Args:
            config: Configuration object
        """
        self.config = config
        self._connection = None
        self._engine = None
    
    def _load_private_key(self, key_path: str, passphrase: Optional[str] = None):
        """Load private key from file for key pair authentication.
        
        Args:
            key_path: Path to private key file
            passphrase: Optional passphrase for encrypted private key
            
        Returns:
            Loaded private key object
        """
        key_file = Path(key_path)
        
        if not key_file.exists():
            raise FileNotFoundError(f"Private key file not found: {key_path}")
        
        logger.info(f"Loading private key from: {key_path}")
        
        try:
            # Handle base64 encoded keys (like .der.b64 files)
            if key_path.endswith('.b64'):
                # Try different encodings to handle BOM and encoding issues
                encodings = ['utf-8-sig', 'utf-16', 'utf-8', 'latin1']
                decoded_content = None
                
                for encoding in encodings:
                    try:
                        with open(key_file, 'r', encoding=encoding) as f:
                            content = f.read().strip()
                        # Remove any BOM characters
                        content = content.lstrip('\ufeff').lstrip('\ufffe')
                        # Test if it's valid base64
                        decoded_content = base64.b64decode(content)
                        logger.info(f"Successfully decoded base64 key using {encoding} encoding")
                        break
                    except Exception:
                        continue
                
                if decoded_content is None:
                    raise ValueError("Could not decode base64 key with any encoding")
                    
                key_data = decoded_content
            else:
                # Read as binary for DER files
                with open(key_file, 'rb') as f:
                    key_data = f.read()
            
            # Load the private key
            if passphrase:
                passphrase_bytes = passphrase.encode('utf-8')
            else:
                passphrase_bytes = None
                
            try:
                # Try PKCS8 format first (most common)
                private_key = serialization.load_der_private_key(
                    key_data, password=passphrase_bytes
                )
            except ValueError:
                try:
                    # Try PEM format
                    private_key = serialization.load_pem_private_key(
                        key_data, password=passphrase_bytes
                    )
                except ValueError:
                    raise ValueError("Unable to load private key. Ensure it's in DER or PEM format.")
            
            logger.info("Private key loaded successfully")
            return private_key
            
        except Exception as e:
            logger.error(f"Failed to load private key: {e}")
            raise
    
    @contextmanager
    def get_connection(self) -> Generator[snowflake.connector.SnowflakeConnection, None, None]:
        """Get a Snowflake connection context manager that always suspends the warehouse on exit."""
        conn = None
        warehouse = None
        try:
            sf_config = self.config.get_snowflake_config()
            # Validate required configuration
            required_fields = ['account', 'user', 'database']
            missing_fields = [field for field in required_fields if not sf_config.get(field)]
            if missing_fields:
                raise ValueError(f"Missing required Snowflake configuration: {missing_fields}")
            # Check authentication method
            if not sf_config.get('private_key_path') and not sf_config.get('password'):
                raise ValueError("Either private_key_path or password must be provided for Snowflake authentication")
            logger.info(f"Connecting to Snowflake account: {sf_config['account']}")
            # Connection parameters
            conn_params = {
                'account': sf_config['account'],
                'user': sf_config['user'],
                'database': sf_config['database'],
                'schema': sf_config['schema'],
                'warehouse': sf_config.get('warehouse'),
                'role': sf_config.get('role'),
                'autocommit': True
            }
            warehouse = sf_config.get('warehouse')
            # Use key pair authentication if available
            if sf_config.get('private_key_path'):
                logger.info("Using private key authentication")
                try:
                    private_key = self._load_private_key(
                        sf_config['private_key_path'],
                        sf_config.get('private_key_passphrase')
                    )
                    # Convert to DER format for Snowflake connector
                    pkb = private_key.private_bytes(
                        encoding=serialization.Encoding.DER,
                        format=serialization.PrivateFormat.PKCS8,
                        encryption_algorithm=serialization.NoEncryption()
                    )
                    conn_params['private_key'] = pkb
                    logger.info(f"Private key configured for user: {sf_config['user']}")
                except Exception as e:
                    logger.error(f"Failed to configure private key: {e}")
                    # Fallback to password if available
                    if sf_config.get('password'):
                        logger.info("Falling back to password authentication")
                        conn_params['password'] = sf_config['password']
                    else:
                        raise
            else:
                # Use password authentication (may require MFA)
                logger.info("Using password authentication")
                conn_params['password'] = sf_config['password']
                logger.warning("Password authentication may require MFA. Consider using key pair authentication.")
            conn = snowflake.connector.connect(**conn_params)
            logger.info("Successfully connected to Snowflake")
            yield conn
        except Exception as e:
            logger.error(f"Failed to connect to Snowflake: {e}")
            raise
        finally:
            # Always attempt to suspend the warehouse if possible
            if conn and warehouse:
                try:
                    cursor = conn.cursor()
                    cursor.execute(f"ALTER WAREHOUSE {warehouse} SUSPEND")
                    logger.info(f"Warehouse {warehouse} suspended.")
                    cursor.close()
                except Exception as suspend_err:
                    logger.warning(f"Could not suspend warehouse {warehouse}: {suspend_err}")
            if conn:
                conn.close()
                logger.info("Snowflake connection closed")
    
    def execute_query(self, query: str, params: Optional[Dict[str, Any]] = None) -> pd.DataFrame:
        """Execute a query and return results as DataFrame.
        
        Args:
            query: SQL query to execute
            params: Query parameters
            
        Returns:
            Query results as pandas DataFrame
        """
        with self.get_connection() as conn:
            logger.debug(f"Executing query: {query[:100]}...")
            
            cursor = conn.cursor()
            try:
                if params:
                    cursor.execute(query, params)
                else:
                    cursor.execute(query)
                
                # Fetch results and column names
                results = cursor.fetchall()
                columns = [desc[0] for desc in cursor.description] if cursor.description else []
                
                return pd.DataFrame(results, columns=columns)
                
            finally:
                cursor.close()
    
    def get_table_count(self, schema: str, table: str) -> int:
        """Get row count for a table.
        
        Args:
            schema: Schema name
            table: Table name
            
        Returns:
            Number of rows in table
        """
        query = f"SELECT COUNT(*) as count FROM {schema}.{table}"
        result = self.execute_query(query)
        return result['count'].iloc[0] if not result.empty else 0
    
    def export_table_batch(self, schema: str, table: str, offset: int = 0, 
                          limit: int = 10000, order_by: Optional[str] = None) -> pd.DataFrame:
        """Export a batch of data from a table.
        
        Args:
            schema: Schema name
            table: Table name
            offset: Starting row offset
            limit: Maximum number of rows to return
            order_by: Column to order by for consistent pagination
            
        Returns:
            DataFrame with table data
        """
        query = f"SELECT * FROM {schema}.{table}"
        
        if order_by:
            query += f" ORDER BY {order_by}"
        
        query += f" LIMIT {limit} OFFSET {offset}"
        
        return self.execute_query(query)
    
    def get_max_timestamp(self, schema: str, table: str, timestamp_column: str) -> Optional[str]:
        """Get the maximum timestamp value from a table.
        
        Args:
            schema: Schema name
            table: Table name
            timestamp_column: Name of timestamp column
            
        Returns:
            Maximum timestamp as string, or None if no data
        """
        query = f"SELECT MAX({timestamp_column}) as max_ts FROM {schema}.{table}"
        result = self.execute_query(query)
        
        if not result.empty and result['max_ts'].iloc[0] is not None:
            return str(result['max_ts'].iloc[0])
        return None


class PostgreSQLConnection:
    """Manages PostgreSQL database connections."""
    
    def __init__(self, config: Config):
        """Initialize PostgreSQL connection manager.
        
        Args:
            config: Configuration object
        """
        self.config = config
        self._engine = None
    
    @contextmanager
    def get_connection(self) -> Generator[psycopg2.extensions.connection, None, None]:
        """Get a PostgreSQL connection context manager."""
        conn = None
        try:
            pg_config = self.config.get_postgres_config()
            
            # Validate required configuration
            required_fields = ['host', 'database', 'user']
            missing_fields = [field for field in required_fields if not pg_config.get(field)]
            if missing_fields:
                raise ValueError(f"Missing required PostgreSQL configuration: {missing_fields}")
            
            logger.info(f"Connecting to PostgreSQL: {pg_config['host']}:{pg_config['port']}")
            
            conn = psycopg2.connect(
                host=pg_config['host'],
                port=pg_config['port'],
                database=pg_config['database'],
                user=pg_config['user'],
                password=pg_config['password']
            )
            
            logger.info("Successfully connected to PostgreSQL")
            yield conn
            
        except Exception as e:
            logger.error(f"Failed to connect to PostgreSQL: {e}")
            raise
        finally:
            if conn:
                conn.close()
                logger.info("PostgreSQL connection closed")
    
    def get_engine(self):
        """Get SQLAlchemy engine for pandas operations."""
        if self._engine is None:
            pg_config = self.config.get_postgres_config()
            connection_string = (
                f"postgresql://{pg_config['user']}:{pg_config['password']}@"
                f"{pg_config['host']}:{pg_config['port']}/{pg_config['database']}"
            )
            self._engine = create_engine(connection_string)
        return self._engine
    
    def execute_ddl(self, ddl_statements: str) -> None:
        """Execute DDL statements.
        
        Args:
            ddl_statements: DDL SQL statements to execute
        """
        with self.get_connection() as conn:
            cursor = conn.cursor()
            try:
                logger.info("Executing DDL statements")
                cursor.execute(ddl_statements)
                conn.commit()
                logger.info("DDL statements executed successfully")
            except Exception as e:
                conn.rollback()
                logger.error(f"Failed to execute DDL: {e}")
                raise
            finally:
                cursor.close()
    
    def create_schema(self, schema_name: str) -> None:
        """Create a schema if it doesn't exist.
        
        Args:
            schema_name: Name of schema to create
        """
        ddl = f"CREATE SCHEMA IF NOT EXISTS {schema_name};"
        self.execute_ddl(ddl)
        logger.info(f"Schema '{schema_name}' created/verified")
    
    def table_exists(self, schema: str, table: str) -> bool:
        """Check if a table exists.
        
        Args:
            schema: Schema name
            table: Table name
            
        Returns:
            True if table exists, False otherwise
        """
        query = """
        SELECT EXISTS (
            SELECT 1 FROM information_schema.tables 
            WHERE table_schema = %s AND table_name = %s
        );
        """
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute(query, (schema, table))
                result = cursor.fetchone()
                return result[0] if result else False
            finally:
                cursor.close()
    
    def get_table_count(self, schema: str, table: str) -> int:
        """Get row count for a table.
        
        Args:
            schema: Schema name
            table: Table name
            
        Returns:
            Number of rows in table
        """
        query = f"SELECT COUNT(*) FROM {schema}.{table}"
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            try:
                cursor.execute(query)
                result = cursor.fetchone()
                return result[0] if result else 0
            finally:
                cursor.close()
    
    def bulk_insert_dataframe(self, df: pd.DataFrame, schema: str, table: str, 
                             if_exists: str = 'append') -> None:
        """Bulk insert DataFrame into PostgreSQL table.
        
        Args:
            df: DataFrame to insert
            schema: Target schema name
            table: Target table name
            if_exists: What to do if table exists ('append', 'replace', 'fail')
        """
        if df.empty:
            logger.warning(f"DataFrame is empty, skipping insert to {schema}.{table}")
            return
        
        engine = self.get_engine()
        table_name = f"{schema}.{table}"
        
        logger.info(f"Inserting {len(df)} rows into {table_name}")
        
        try:
            df.to_sql(
                name=table,
                con=engine,
                schema=schema,
                if_exists=if_exists,
                index=False,
                method='multi',
                chunksize=1000
            )
            logger.info(f"Successfully inserted data into {table_name}")
        except Exception as e:
            logger.error(f"Failed to insert data into {table_name}: {e}")
            raise
    
    def upsert_dataframe(self, df: pd.DataFrame, schema: str, table: str, 
                        primary_keys: list) -> None:
        """Upsert DataFrame into PostgreSQL table using ON CONFLICT.
        
        Args:
            df: DataFrame to upsert
            schema: Target schema name  
            table: Target table name
            primary_keys: List of primary key column names
        """
        if df.empty:
            logger.warning(f"DataFrame is empty, skipping upsert to {schema}.{table}")
            return
        
        logger.info(f"Upserting {len(df)} rows into {schema}.{table}")
        
        # Convert DataFrame to list of tuples
        data = [tuple(row) for row in df.values]
        columns = list(df.columns)
        
        # Create INSERT ... ON CONFLICT statement
        columns_str = ", ".join(columns)
        values_placeholder = ", ".join(["%s"] * len(columns))
        pk_constraint = ", ".join(primary_keys)
        
        # Create UPDATE clause for non-PK columns
        update_columns = [col for col in columns if col not in primary_keys]
        update_clause = ", ".join([f"{col} = EXCLUDED.{col}" for col in update_columns])
        
        insert_query = f"""
        INSERT INTO {schema}.{table} ({columns_str})
        VALUES %s
        ON CONFLICT ({pk_constraint})
        DO UPDATE SET {update_clause}
        """
        
        with self.get_connection() as conn:
            cursor = conn.cursor()
            try:
                execute_values(
                    cursor, insert_query, data, template=None, page_size=1000
                )
                conn.commit()
                logger.info(f"Successfully upserted data into {schema}.{table}")
            except Exception as e:
                conn.rollback()
                logger.error(f"Failed to upsert data into {schema}.{table}: {e}")
                raise
            finally:
                cursor.close()
    
    def vacuum_table(self, schema: str, table: str) -> None:
        """Vacuum and analyze a table for performance.
        
        Args:
            schema: Schema name
            table: Table name
        """
        logger.info(f"Vacuuming table {schema}.{table}")
        
        with self.get_connection() as conn:
            # Set autocommit for VACUUM
            conn.autocommit = True
            cursor = conn.cursor()
            try:
                cursor.execute(f"VACUUM ANALYZE {schema}.{table}")
                logger.info(f"Successfully vacuumed {schema}.{table}")
            except Exception as e:
                logger.error(f"Failed to vacuum {schema}.{table}: {e}")
                raise
            finally:
                cursor.close()
                conn.autocommit = False