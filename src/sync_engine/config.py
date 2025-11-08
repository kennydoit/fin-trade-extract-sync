"""Configuration management for the sync engine."""

import os
import yaml
from pathlib import Path
from typing import Dict, Any, Optional
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


class Config:
    """Configuration manager for database sync operations."""
    
    def __init__(self, config_path: Optional[str] = None):
        """Initialize configuration.
        
        Args:
            config_path: Path to YAML config file. If None, uses default.
        """
        if config_path is None:
            config_path = Path(__file__).parent.parent.parent / "config" / "sync_config.yaml"
        
        self.config_path = Path(config_path)
        self._config = {}
        self._load_config()
    
    def _load_config(self):
        """Load configuration from YAML file."""
        if self.config_path.exists():
            with open(self.config_path, 'r') as f:
                self._config = yaml.safe_load(f) or {}
    
    def get_snowflake_config(self) -> Dict[str, Any]:
        """Get Snowflake connection configuration."""
        config = {
            'account': os.getenv('SNOWFLAKE_ACCOUNT') or self._config.get('snowflake', {}).get('account'),
            'user': os.getenv('SNOWFLAKE_USER') or self._config.get('snowflake', {}).get('user'),
            'database': os.getenv('SNOWFLAKE_DATABASE') or self._config.get('snowflake', {}).get('database', 'FIN_TRADE_EXTRACT'),
            'schema': os.getenv('SNOWFLAKE_SCHEMA') or self._config.get('snowflake', {}).get('schema', 'RAW'),
            'warehouse': os.getenv('SNOWFLAKE_WAREHOUSE') or self._config.get('snowflake', {}).get('warehouse'),
            'role': os.getenv('SNOWFLAKE_ROLE') or self._config.get('snowflake', {}).get('role'),
        }
        
        # Authentication: Key pair takes precedence over password
        private_key_path = os.getenv('SNOWFLAKE_PRIVATE_KEY_PATH') or self._config.get('snowflake', {}).get('private_key_path')
        private_key_passphrase = os.getenv('SNOWFLAKE_PRIVATE_KEY_PASSPHRASE') or self._config.get('snowflake', {}).get('private_key_passphrase')
        
        if private_key_path:
            config['private_key_path'] = private_key_path
            if private_key_passphrase:
                config['private_key_passphrase'] = private_key_passphrase
        else:
            # Fallback to password authentication
            config['password'] = os.getenv('SNOWFLAKE_PASSWORD') or self._config.get('snowflake', {}).get('password')
        
        return config
    
    def get_postgres_config(self) -> Dict[str, Any]:
        """Get PostgreSQL connection configuration."""
        return {
            'host': os.getenv('POSTGRES_HOST') or self._config.get('postgres', {}).get('host', 'localhost'),
            'port': int(os.getenv('POSTGRES_PORT') or self._config.get('postgres', {}).get('port', 5432)),
            'database': os.getenv('POSTGRES_DATABASE') or self._config.get('postgres', {}).get('database', 'fin_trade_sync'),
            'user': os.getenv('POSTGRES_USER') or self._config.get('postgres', {}).get('user', 'postgres'),
            'password': os.getenv('POSTGRES_PASSWORD') or self._config.get('postgres', {}).get('password'),
        }
    
    def get_sync_config(self) -> Dict[str, Any]:
        """Get synchronization configuration."""
        default_config = {
            'batch_size': 10000,
            'max_retries': 3,
            'retry_delay': 30,
            'enable_parallel_sync': True,
            'max_parallel_tables': 4,
            'vacuum_after_sync': True,
            'full_sync_tables': [],  # Tables that need full refresh instead of incremental
            'exclude_tables': [],    # Tables to skip during sync
        }
        
        sync_config = self._config.get('sync', {})
        return {**default_config, **sync_config}
    
    def get_logging_config(self) -> Dict[str, Any]:
        """Get logging configuration."""
        default_config = {
            'level': 'INFO',
            'format': '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            'file': 'logs/sync_engine.log',
            'max_size_mb': 100,
            'backup_count': 5,
        }
        
        logging_config = self._config.get('logging', {})
        return {**default_config, **logging_config}