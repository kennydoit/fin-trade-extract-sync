# Fin Trade Extract Sync

A comprehensive data synchronization engine for transferring financial data from Snowflake to PostgreSQL with incremental sync capabilities.

## 🏗️ Architecture

This system provides:
- **Schema Mapping**: Automatic conversion from Snowflake to PostgreSQL schema
- **Initial Bulk Transfer**: Efficient batch processing of large datasets 
- **Incremental Sync**: Change detection using load timestamps
- **Monitoring**: Comprehensive logging, metrics, and health checking
- **Configuration Management**: Flexible YAML and environment variable configuration

## 📋 Features

- ✅ **Automatic Schema Migration** - Convert Snowflake DDL to PostgreSQL
- ✅ **Batch Processing** - Handle large tables with configurable batch sizes
- ✅ **Parallel Processing** - Sync multiple tables concurrently
- ✅ **Incremental Updates** - Detect and sync only changed data
- ✅ **Data Type Conversion** - Handle VARIANT, ARRAY, and other Snowflake types
- ✅ **Error Handling** - Comprehensive retry logic and error reporting
- ✅ **Monitoring** - Built-in health checks and sync status tracking
- ✅ **CLI Interface** - Easy-to-use command line tools

## 🚀 Quick Start

### 1. Prerequisites

- Python 3.13+
- PostgreSQL 12+
- Snowflake account with appropriate permissions
- Access to your Snowflake schema metadata

### 2. Installation

```bash
# Clone the repository
git clone https://github.com/kennydoit/fin-trade-extract-sync.git
cd fin-trade-extract-sync

# Install dependencies
pip install -e .
```

### 3. Configuration

```bash
# Copy configuration templates
cp config/sync_config.yaml.example config/sync_config.yaml
cp .env.example .env

# Edit configuration files with your database credentials
# .env - Database connection details
# config/sync_config.yaml - Sync behavior settings
```

### 4. Export Schema Information

Run these queries in Snowflake and save the results as CSV files:

**Tables:**
```sql
SELECT 
    TABLE_CATALOG, TABLE_SCHEMA, TABLE_NAME, TABLE_TYPE, ROW_COUNT, BYTES
FROM INFORMATION_SCHEMA.TABLES 
WHERE TABLE_SCHEMA != 'INFORMATION_SCHEMA'
ORDER BY TABLE_SCHEMA, TABLE_NAME;
```

**Columns:**
```sql
SELECT 
    TABLE_SCHEMA, TABLE_NAME, COLUMN_NAME, DATA_TYPE, IS_NULLABLE,
    COLUMN_DEFAULT, CHARACTER_MAXIMUM_LENGTH, NUMERIC_PRECISION, NUMERIC_SCALE
FROM INFORMATION_SCHEMA.COLUMNS 
WHERE TABLE_SCHEMA != 'INFORMATION_SCHEMA'
ORDER BY TABLE_SCHEMA, TABLE_NAME, ORDINAL_POSITION;
```

### 5. Run Initial Setup

```bash
# Set up PostgreSQL schema
python scripts/sync_cli.py setup-schema \
    --tables-csv "path/to/tables.csv" \
    --columns-csv "path/to/columns.csv"

# Run initial bulk data transfer
python scripts/sync_cli.py initial-sync \
    --tables-csv "path/to/tables.csv" \
    --columns-csv "path/to/columns.csv"
```

### 6. Set up Incremental Sync

```bash
# Run incremental sync (typically scheduled)
python scripts/sync_cli.py incremental-sync \
    --tables-csv "path/to/tables.csv" \
    --columns-csv "path/to/columns.csv"
```

## 📖 Usage Guide

### CLI Commands

The sync engine provides a comprehensive CLI interface:

```bash
# Setup PostgreSQL schema from Snowflake
python scripts/sync_cli.py setup-schema \
    --tables-csv tables.csv \
    --columns-csv columns.csv \
    --target-schema raw

# Initial bulk data transfer
python scripts/sync_cli.py initial-sync \
    --tables-csv tables.csv \
    --columns-csv columns.csv \
    --source-schema RAW \
    --target-schema raw

# Incremental sync (daily/hourly)
python scripts/sync_cli.py incremental-sync \
    --tables-csv tables.csv \
    --columns-csv columns.csv

# Sync specific tables only
python scripts/sync_cli.py incremental-sync \
    --tables-csv tables.csv \
    --columns-csv columns.csv \
    --tables "TIME_SERIES_DAILY_ADJUSTED,BALANCE_SHEET"

# Force full refresh for all tables
python scripts/sync_cli.py incremental-sync \
    --tables-csv tables.csv \
    --columns-csv columns.csv \
    --force-full

# Check system health
python scripts/sync_cli.py health-check

# View sync status
python scripts/sync_cli.py status \
    --tables-csv tables.csv \
    --columns-csv columns.csv
```

### Configuration Options

**Environment Variables** (`.env`):
```bash
SNOWFLAKE_ACCOUNT=your_account.snowflakecomputing.com
SNOWFLAKE_USER=your_username
SNOWFLAKE_PASSWORD=your_password
SNOWFLAKE_DATABASE=FIN_TRADE_EXTRACT
SNOWFLAKE_WAREHOUSE=your_warehouse

POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DATABASE=fin_trade_sync
POSTGRES_USER=postgres
POSTGRES_PASSWORD=your_password
```

**Sync Configuration** (`config/sync_config.yaml`):
```yaml
sync:
  batch_size: 10000          # Rows per batch
  enable_parallel_sync: true # Parallel table processing
  max_parallel_tables: 4     # Max concurrent tables
  vacuum_after_sync: true    # VACUUM tables after sync
  
  # Tables requiring full refresh
  full_sync_tables:
    - "EARNINGS_CALL_TRANSCRIPT_UNSPLIT"
    - "ETF_PROFILE"
  
  # Tables to exclude from sync
  exclude_tables:
    - "TIME_SERIES_STAGING"
    - "LISTING_STATUS_STAGING"
```

## 🏛️ Schema Mapping

The system automatically converts Snowflake data types to PostgreSQL equivalents:

| Snowflake Type | PostgreSQL Type | Notes |
|----------------|-----------------|--------|
| TEXT | VARCHAR/TEXT | Uses length if specified |
| NUMBER(p,s) | NUMERIC(p,s) | Converts to appropriate integer types when scale=0 |
| DATE | DATE | Direct mapping |
| TIMESTAMP_NTZ | TIMESTAMP | Without timezone |
| TIMESTAMP_LTZ | TIMESTAMP WITH TIME ZONE | With timezone |
| VARIANT | JSONB | JSON data storage |
| ARRAY | JSONB | Array stored as JSON |
| BOOLEAN | BOOLEAN | Direct mapping |

## 🔄 Sync Strategies

### Initial Transfer
- **Batch Processing**: Large tables processed in configurable batches
- **Parallel Execution**: Multiple small tables processed concurrently  
- **Progress Tracking**: Real-time progress reporting
- **Error Recovery**: Failed batches logged and can be retried

### Incremental Updates
- **Timestamp Detection**: Uses `LOAD_DATE`, `UPDATED_AT`, or similar columns
- **Upsert Logic**: Updates existing records, inserts new ones
- **Change Detection**: Only processes records modified since last sync
- **Full Refresh Option**: Some tables can be configured for complete refresh

## 📊 Monitoring & Logging

### Logging
- **Structured Logging**: JSON format for easy parsing
- **Multiple Levels**: DEBUG, INFO, WARNING, ERROR, CRITICAL
- **File Rotation**: Automatic log file rotation
- **Metrics Tracking**: Separate metrics log in JSONL format

### Health Monitoring
- **Database Connectivity**: Tests connections to both databases
- **Table Freshness**: Monitors last sync timestamps
- **Health Score**: Numeric health rating (0-100)
- **Status Reporting**: Detailed sync status for all tables

### Performance Metrics
- **Rows Per Second**: Transfer rate tracking
- **Duration Monitoring**: End-to-end timing
- **Error Rates**: Failed operation tracking
- **Resource Usage**: Memory and CPU monitoring (optional)

## 🛠️ Development

### Project Structure
```
fin-trade-extract-sync/
├── src/sync_engine/          # Core sync engine modules
│   ├── config.py             # Configuration management
│   ├── database.py           # Database connections
│   ├── schema_mapper.py      # Schema conversion
│   ├── initial_transfer.py   # Bulk data transfer
│   ├── incremental_sync.py   # Incremental updates
│   └── monitoring.py         # Logging and monitoring
├── scripts/                  # CLI and utility scripts
│   └── sync_cli.py          # Main CLI interface
├── config/                   # Configuration files
│   └── sync_config.yaml.example
├── logs/                     # Log output directory
└── README.md
```

### Adding Custom Tables
1. Update your Snowflake schema exports (CSV files)
2. Modify `sync_config.yaml` if special handling needed
3. Run schema setup and sync commands

### Troubleshooting
- **Connection Issues**: Check `.env` file and network connectivity
- **Schema Errors**: Verify CSV files match current Snowflake schema
- **Performance Issues**: Adjust `batch_size` and `max_parallel_tables`
- **Data Type Issues**: Check schema mapping in logs

## 🔐 Security Considerations

- Store credentials in environment variables, not config files
- Use database roles with minimal required permissions
- Enable SSL/TLS for database connections
- Regular security updates for dependencies
- Monitor access logs and sync activities

## 📈 Performance Tuning

### Snowflake Optimization
- Use appropriate warehouse size for data volume
- Consider clustering keys for large tables
- Monitor query performance and costs

### PostgreSQL Optimization  
- Create appropriate indexes on frequently queried columns
- Configure `shared_buffers` and other memory settings
- Use connection pooling for high-frequency syncs
- Regular VACUUM and ANALYZE operations

### Sync Engine Tuning
- Adjust batch sizes based on available memory
- Use parallel processing for multiple small tables
- Exclude unnecessary tables from sync
- Schedule incremental syncs based on data change frequency

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## 📞 Support

For questions or issues:
1. Check the troubleshooting section above
2. Review logs in the `logs/` directory
3. Open an issue on GitHub with detailed error information