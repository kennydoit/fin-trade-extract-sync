"""Schema mapping utilities for Snowflake to PostgreSQL conversion."""

import csv
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


@dataclass
class ColumnInfo:
    """Information about a database column."""
    name: str
    data_type: str
    is_nullable: bool
    default_value: Optional[str] = None
    max_length: Optional[int] = None
    precision: Optional[int] = None
    scale: Optional[int] = None


@dataclass
class TableInfo:
    """Information about a database table."""
    schema_name: str
    table_name: str
    columns: List[ColumnInfo]
    primary_key: List[str]
    row_count: int = 0
    size_bytes: int = 0


class SchemaMapper:
    """Maps Snowflake schema to PostgreSQL schema."""
    
    # Snowflake to PostgreSQL type mapping
    TYPE_MAPPING = {
        'TEXT': 'TEXT',
        'VARCHAR': 'VARCHAR',
        'CHAR': 'CHAR',
        'STRING': 'TEXT',
        'NUMBER': 'NUMERIC',
        'DECIMAL': 'DECIMAL',
        'NUMERIC': 'NUMERIC',
        'INT': 'INTEGER',
        'INTEGER': 'INTEGER',
        'BIGINT': 'BIGINT',
        'SMALLINT': 'SMALLINT',
        'TINYINT': 'SMALLINT',
        'BYTEINT': 'SMALLINT',
        'FLOAT': 'DOUBLE PRECISION',
        'FLOAT4': 'REAL',
        'FLOAT8': 'DOUBLE PRECISION',
        'DOUBLE': 'DOUBLE PRECISION',
        'REAL': 'REAL',
        'DATE': 'DATE',
        'DATETIME': 'TIMESTAMP',
        'TIME': 'TIME',
        'TIMESTAMP': 'TIMESTAMP',
        'TIMESTAMP_LTZ': 'TIMESTAMP WITH TIME ZONE',
        'TIMESTAMP_NTZ': 'TIMESTAMP WITHOUT TIME ZONE',
        'TIMESTAMP_TZ': 'TIMESTAMP WITH TIME ZONE',
        'BOOLEAN': 'BOOLEAN',
        'VARIANT': 'JSONB',
        'OBJECT': 'JSONB',
        'ARRAY': 'JSONB',
        'BINARY': 'BYTEA',
        'VARBINARY': 'BYTEA',
    }
    
    def __init__(self):
        """Initialize the schema mapper."""
        self.tables: Dict[str, TableInfo] = {}
        self.primary_keys: Dict[str, List[str]] = {}
    
    def load_schema_from_csv(self, tables_csv: str, columns_csv: str, 
                           primary_keys_csv: Optional[str] = None) -> None:
        """Load schema information from CSV files.
        
        Args:
            tables_csv: Path to CSV with table information
            columns_csv: Path to CSV with column information  
            primary_keys_csv: Path to CSV with primary key information (optional)
        """
        logger.info("Loading schema information from CSV files")
        
        # Load table information
        self._load_tables_from_csv(tables_csv)
        
        # Load column information
        self._load_columns_from_csv(columns_csv)
        
        # Load primary key information if available
        if primary_keys_csv:
            self._load_primary_keys_from_csv(primary_keys_csv)
    
    def _load_tables_from_csv(self, csv_path: str) -> None:
        """Load table information from CSV."""
        with open(csv_path, 'r', newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                table_key = f"{row['TABLE_SCHEMA']}.{row['TABLE_NAME']}"
                self.tables[table_key] = TableInfo(
                    schema_name=row['TABLE_SCHEMA'],
                    table_name=row['TABLE_NAME'],
                    columns=[],
                    primary_key=[],
                    row_count=int(row.get('ROW_COUNT', 0)),
                    size_bytes=int(row.get('BYTES', 0))
                )
    
    def _load_columns_from_csv(self, csv_path: str) -> None:
        """Load column information from CSV."""
        with open(csv_path, 'r', newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                table_key = f"{row['TABLE_SCHEMA']}.{row['TABLE_NAME']}"
                
                if table_key in self.tables:
                    column = ColumnInfo(
                        name=row['COLUMN_NAME'],
                        data_type=row['DATA_TYPE'],
                        is_nullable=row['IS_NULLABLE'].upper() == 'YES',
                        default_value=row.get('COLUMN_DEFAULT'),
                        max_length=int(row['CHARACTER_MAXIMUM_LENGTH']) if row.get('CHARACTER_MAXIMUM_LENGTH') else None,
                        precision=int(row['NUMERIC_PRECISION']) if row.get('NUMERIC_PRECISION') else None,
                        scale=int(row['NUMERIC_SCALE']) if row.get('NUMERIC_SCALE') else None
                    )
                    self.tables[table_key].columns.append(column)
    
    def _load_primary_keys_from_csv(self, csv_path: str) -> None:
        """Load primary key information from CSV."""
        with open(csv_path, 'r', newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            pk_dict = {}
            
            for row in reader:
                table_key = f"{row['schema_name']}.{row['table_name']}"
                column = row['column_name']
                
                if table_key not in pk_dict:
                    pk_dict[table_key] = []
                pk_dict[table_key].append(column)
            
            # Update table info with primary keys
            for table_key, pk_columns in pk_dict.items():
                if table_key in self.tables:
                    self.tables[table_key].primary_key = pk_columns
    
    def map_snowflake_type_to_postgres(self, sf_type: str, precision: Optional[int] = None, 
                                     scale: Optional[int] = None, max_length: Optional[int] = None) -> str:
        """Map Snowflake data type to PostgreSQL data type.
        
        Args:
            sf_type: Snowflake data type
            precision: Numeric precision
            scale: Numeric scale
            max_length: Maximum character length
            
        Returns:
            PostgreSQL data type string
        """
        base_type = sf_type.upper()
        
        # Handle TEXT with length
        if base_type == 'TEXT' and max_length and max_length < 16777216:
            return f'VARCHAR({max_length})'
        
        # Handle NUMBER with precision/scale
        if base_type == 'NUMBER':
            if precision and scale is not None:
                if scale == 0:
                    # Integer type
                    if precision <= 4:
                        return 'SMALLINT'
                    elif precision <= 9:
                        return 'INTEGER'
                    else:
                        return 'BIGINT'
                else:
                    return f'NUMERIC({precision},{scale})'
            else:
                return 'NUMERIC'
        
        # Default mapping
        return self.TYPE_MAPPING.get(base_type, 'TEXT')
    
    def generate_postgres_ddl(self, table_info: TableInfo, target_schema: str = 'raw') -> str:
        """Generate PostgreSQL DDL for a table.
        
        Args:
            table_info: Table information
            target_schema: Target PostgreSQL schema name
            
        Returns:
            DDL statement as string
        """
        ddl_parts = []
        
        # Create table statement
        ddl_parts.append(f"CREATE TABLE IF NOT EXISTS {target_schema}.{table_info.table_name.lower()} (")
        
        # Add columns
        column_defs = []
        for col in table_info.columns:
            pg_type = self.map_snowflake_type_to_postgres(
                col.data_type, col.precision, col.scale, col.max_length
            )
            
            null_constraint = "" if col.is_nullable else " NOT NULL"
            default_clause = f" DEFAULT {col.default_value}" if col.default_value else ""
            
            column_def = f"    {col.name.lower()} {pg_type}{null_constraint}{default_clause}"
            column_defs.append(column_def)
        
        ddl_parts.append(",\n".join(column_defs))
        
        # Add primary key constraint if exists
        if table_info.primary_key:
            pk_columns = ", ".join([col.lower() for col in table_info.primary_key])
            ddl_parts.append(f",\n    PRIMARY KEY ({pk_columns})")
        
        ddl_parts.append("\n);")
        
        # Add indexes for performance
        indexes = self._generate_indexes(table_info, target_schema)
        if indexes:
            ddl_parts.extend(["", "-- Indexes"])
            ddl_parts.extend(indexes)
        
        return "\n".join(ddl_parts)
    
    def _generate_indexes(self, table_info: TableInfo, target_schema: str) -> List[str]:
        """Generate useful indexes for a table."""
        indexes = []
        table_name = table_info.table_name.lower()
        
        # Create indexes on common columns
        for col in table_info.columns:
            col_name = col.name.lower()
            
            # Index on load_date columns for incremental sync
            if 'load_date' in col_name or 'updated_at' in col_name or 'created_at' in col_name:
                index_name = f"idx_{table_name}_{col_name}"
                indexes.append(f"CREATE INDEX IF NOT EXISTS {index_name} ON {target_schema}.{table_name} ({col_name});")
            
            # Index on symbol columns for financial data
            elif 'symbol' in col_name and col_name != 'symbol_id':
                index_name = f"idx_{table_name}_{col_name}"
                indexes.append(f"CREATE INDEX IF NOT EXISTS {index_name} ON {target_schema}.{table_name} ({col_name});")
            
            # Index on date columns
            elif col.data_type.upper() in ['DATE', 'TIMESTAMP', 'TIMESTAMP_NTZ'] and col_name not in ['load_date', 'updated_at', 'created_at']:
                index_name = f"idx_{table_name}_{col_name}"
                indexes.append(f"CREATE INDEX IF NOT EXISTS {index_name} ON {target_schema}.{table_name} ({col_name});")
        
        return indexes
    
    def get_table_info(self, schema_name: str, table_name: str) -> Optional[TableInfo]:
        """Get table information by schema and table name."""
        table_key = f"{schema_name}.{table_name}"
        return self.tables.get(table_key)
    
    def get_all_tables(self) -> List[TableInfo]:
        """Get all table information."""
        return list(self.tables.values())
    
    def get_tables_by_size(self, ascending: bool = True) -> List[TableInfo]:
        """Get tables sorted by size.
        
        Args:
            ascending: If True, sort from smallest to largest
            
        Returns:
            List of tables sorted by row count
        """
        return sorted(self.tables.values(), key=lambda t: t.row_count, reverse=not ascending)