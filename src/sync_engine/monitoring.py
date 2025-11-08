"""Logging and monitoring utilities for the sync engine."""

import logging
import logging.handlers
from pathlib import Path
from typing import Dict, Any, Optional
import json
import time
from functools import wraps
from dataclasses import dataclass, asdict
from datetime import datetime

from .config import Config


@dataclass
class SyncMetrics:
    """Metrics for sync operations."""
    operation: str
    table_name: str
    start_time: datetime
    end_time: Optional[datetime] = None
    rows_processed: int = 0
    bytes_processed: int = 0
    success: bool = False
    error_message: Optional[str] = None
    
    @property
    def duration_seconds(self) -> float:
        """Get duration in seconds."""
        if self.end_time:
            return (self.end_time - self.start_time).total_seconds()
        return 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        data = asdict(self)
        data['start_time'] = self.start_time.isoformat()
        if self.end_time:
            data['end_time'] = self.end_time.isoformat()
        data['duration_seconds'] = self.duration_seconds
        return data


class SyncLogger:
    """Enhanced logger for sync operations with structured logging."""
    
    def __init__(self, config: Config, logger_name: str = 'sync_engine'):
        """Initialize the sync logger.
        
        Args:
            config: Configuration object
            logger_name: Name for the logger
        """
        self.config = config
        self.logging_config = config.get_logging_config()
        self.logger = self._setup_logger(logger_name)
        self.metrics_logger = self._setup_metrics_logger()
    
    def _setup_logger(self, logger_name: str) -> logging.Logger:
        """Set up the main application logger."""
        logger = logging.getLogger(logger_name)
        
        # Clear any existing handlers
        logger.handlers.clear()
        
        # Set logging level
        level = getattr(logging, self.logging_config['level'].upper(), logging.INFO)
        logger.setLevel(level)
        
        # Create formatter
        formatter = logging.Formatter(self.logging_config['format'])
        
        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        console_handler.setLevel(level)
        logger.addHandler(console_handler)
        
        # File handler with rotation
        log_file = Path(self.logging_config['file'])
        log_file.parent.mkdir(parents=True, exist_ok=True)
        
        file_handler = logging.handlers.RotatingFileHandler(
            log_file,
            maxBytes=self.logging_config['max_size_mb'] * 1024 * 1024,
            backupCount=self.logging_config['backup_count']
        )
        file_handler.setFormatter(formatter)
        file_handler.setLevel(level)
        logger.addHandler(file_handler)
        
        return logger
    
    def _setup_metrics_logger(self) -> logging.Logger:
        """Set up separate logger for metrics."""
        metrics_logger = logging.getLogger('sync_metrics')
        metrics_logger.handlers.clear()
        metrics_logger.setLevel(logging.INFO)
        
        # Metrics file handler
        metrics_file = Path(self.logging_config['file']).parent / 'sync_metrics.jsonl'
        metrics_handler = logging.handlers.RotatingFileHandler(
            metrics_file,
            maxBytes=50 * 1024 * 1024,  # 50MB
            backupCount=10
        )
        
        # JSON formatter for metrics
        class JsonFormatter(logging.Formatter):
            def format(self, record):
                return json.dumps({
                    'timestamp': datetime.utcnow().isoformat(),
                    'level': record.levelname,
                    'message': record.getMessage(),
                    **getattr(record, 'extra_data', {})
                })
        
        metrics_handler.setFormatter(JsonFormatter())
        metrics_logger.addHandler(metrics_handler)
        
        return metrics_logger
    
    def log_metrics(self, metrics: SyncMetrics) -> None:
        """Log sync metrics in structured format.
        
        Args:
            metrics: SyncMetrics object to log
        """
        self.metrics_logger.info(
            f"Sync operation completed: {metrics.operation}",
            extra={'extra_data': metrics.to_dict()}
        )
    
    def get_logger(self) -> logging.Logger:
        """Get the main logger instance."""
        return self.logger


def timed_operation(logger: logging.Logger):
    """Decorator to time and log function execution.
    
    Args:
        logger: Logger instance to use
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            logger.info(f"Starting {func.__name__}")
            
            try:
                result = func(*args, **kwargs)
                duration = time.time() - start_time
                logger.info(f"Completed {func.__name__} in {duration:.2f} seconds")
                return result
            except Exception as e:
                duration = time.time() - start_time
                logger.error(f"Failed {func.__name__} after {duration:.2f} seconds: {e}")
                raise
        
        return wrapper
    return decorator


class PerformanceMonitor:
    """Monitor and track sync performance metrics."""
    
    def __init__(self, sync_logger: SyncLogger):
        """Initialize performance monitor.
        
        Args:
            sync_logger: SyncLogger instance
        """
        self.logger = sync_logger.get_logger()
        self.metrics_logger = sync_logger
        self.active_operations: Dict[str, SyncMetrics] = {}
    
    def start_operation(self, operation: str, table_name: str) -> str:
        """Start tracking an operation.
        
        Args:
            operation: Name of the operation
            table_name: Name of the table being processed
            
        Returns:
            Operation ID for tracking
        """
        op_id = f"{operation}_{table_name}_{int(time.time() * 1000)}"
        
        metrics = SyncMetrics(
            operation=operation,
            table_name=table_name,
            start_time=datetime.utcnow()
        )
        
        self.active_operations[op_id] = metrics
        self.logger.info(f"Started operation {operation} for table {table_name} (ID: {op_id})")
        
        return op_id
    
    def end_operation(self, op_id: str, rows_processed: int = 0, 
                     bytes_processed: int = 0, success: bool = True,
                     error_message: Optional[str] = None) -> None:
        """End tracking an operation.
        
        Args:
            op_id: Operation ID from start_operation
            rows_processed: Number of rows processed
            bytes_processed: Number of bytes processed
            success: Whether operation was successful
            error_message: Error message if operation failed
        """
        if op_id not in self.active_operations:
            self.logger.warning(f"Unknown operation ID: {op_id}")
            return
        
        metrics = self.active_operations[op_id]
        metrics.end_time = datetime.utcnow()
        metrics.rows_processed = rows_processed
        metrics.bytes_processed = bytes_processed
        metrics.success = success
        metrics.error_message = error_message
        
        # Log completion
        status = "succeeded" if success else "failed"
        self.logger.info(
            f"Operation {metrics.operation} for table {metrics.table_name} {status}: "
            f"{rows_processed:,} rows in {metrics.duration_seconds:.2f}s"
        )
        
        if error_message:
            self.logger.error(f"Operation error: {error_message}")
        
        # Log metrics
        self.metrics_logger.log_metrics(metrics)
        
        # Remove from active operations
        del self.active_operations[op_id]
    
    def get_active_operations(self) -> Dict[str, SyncMetrics]:
        """Get currently active operations."""
        return self.active_operations.copy()
    
    def log_system_info(self) -> None:
        """Log system information for monitoring."""
        import psutil
        import platform
        
        system_info = {
            'platform': platform.platform(),
            'python_version': platform.python_version(),
            'cpu_count': psutil.cpu_count(),
            'memory_total_gb': round(psutil.virtual_memory().total / (1024**3), 2),
            'memory_available_gb': round(psutil.virtual_memory().available / (1024**3), 2),
            'memory_usage_percent': psutil.virtual_memory().percent,
            'disk_usage_percent': psutil.disk_usage('/').percent if platform.system() != 'Windows' 
                                 else psutil.disk_usage('C:\\').percent
        }
        
        self.logger.info("System information", extra={'extra_data': system_info})


class HealthChecker:
    """Health checking utilities for the sync system."""
    
    def __init__(self, config: Config, sync_logger: SyncLogger):
        """Initialize health checker.
        
        Args:
            config: Configuration object
            sync_logger: SyncLogger instance
        """
        self.config = config
        self.logger = sync_logger.get_logger()
    
    def check_database_connections(self) -> Dict[str, bool]:
        """Check database connection health.
        
        Returns:
            Dictionary with connection status for each database
        """
        from .database import SnowflakeConnection, PostgreSQLConnection
        
        results = {}
        
        # Check Snowflake
        try:
            sf_conn = SnowflakeConnection(self.config)
            with sf_conn.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT 1")
                cursor.fetchone()
            results['snowflake'] = True
            self.logger.info("Snowflake connection: OK")
        except Exception as e:
            results['snowflake'] = False
            self.logger.error(f"Snowflake connection failed: {e}")
        
        # Check PostgreSQL
        try:
            pg_conn = PostgreSQLConnection(self.config)
            with pg_conn.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT 1")
                cursor.fetchone()
            results['postgresql'] = True
            self.logger.info("PostgreSQL connection: OK")
        except Exception as e:
            results['postgresql'] = False
            self.logger.error(f"PostgreSQL connection failed: {e}")
        
        return results
    
    def check_table_freshness(self, max_age_hours: int = 24) -> Dict[str, Dict[str, Any]]:
        """Check if tables have been updated recently.
        
        Args:
            max_age_hours: Maximum age in hours to consider fresh
            
        Returns:
            Dictionary with freshness status for each table
        """
        from .database import PostgreSQLConnection
        
        pg_conn = PostgreSQLConnection(self.config)
        
        query = """
        SELECT 
            table_name,
            last_sync_timestamp,
            sync_status,
            EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - last_sync_timestamp)) / 3600 as hours_since_sync
        FROM sync_tracking
        WHERE last_sync_timestamp IS NOT NULL
        """
        
        results = {}
        
        try:
            with pg_conn.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute(query)
                
                for row in cursor.fetchall():
                    table_name, last_sync, status, hours_since = row
                    
                    is_fresh = hours_since <= max_age_hours if hours_since else False
                    
                    results[table_name] = {
                        'last_sync_timestamp': last_sync.isoformat() if last_sync else None,
                        'sync_status': status,
                        'hours_since_sync': round(hours_since, 2) if hours_since else None,
                        'is_fresh': is_fresh,
                        'is_stale': hours_since > max_age_hours if hours_since else True
                    }
        
        except Exception as e:
            self.logger.error(f"Failed to check table freshness: {e}")
        
        return results
    
    def get_health_summary(self) -> Dict[str, Any]:
        """Get overall health summary.
        
        Returns:
            Dictionary with overall system health status
        """
        connections = self.check_database_connections()
        freshness = self.check_table_freshness()
        
        # Calculate overall health
        all_connections_ok = all(connections.values())
        stale_tables = [name for name, info in freshness.items() if info.get('is_stale', True)]
        
        health_score = 100
        if not all_connections_ok:
            health_score -= 50
        
        if stale_tables:
            health_score -= min(len(stale_tables) * 5, 40)  # Max 40 point deduction
        
        return {
            'health_score': max(health_score, 0),
            'status': 'healthy' if health_score >= 80 else 'degraded' if health_score >= 50 else 'unhealthy',
            'connections': connections,
            'total_tables': len(freshness),
            'stale_tables_count': len(stale_tables),
            'stale_tables': stale_tables,
            'timestamp': datetime.utcnow().isoformat()
        }