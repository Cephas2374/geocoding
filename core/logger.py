"""
Comprehensive logging system for Urban Address Manager
"""
import logging
import logging.handlers
import os
from datetime import datetime
from pathlib import Path
from qgis.core import QgsMessageLog, Qgis


class PluginLogger:
    """Centralized logging for the plugin"""
    
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self._initialized = True
        self.debug_mode = False
        self.log_dir = None
        self.logger = None
        self._setup_logger()
    
    def _setup_logger(self):
        """Initialize the logger"""
        self.logger = logging.getLogger('UrbanAddressManager')
        self.logger.setLevel(logging.DEBUG)
        
        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        console_handler.setFormatter(console_formatter)
        self.logger.addHandler(console_handler)
        
        # File handler - initialize later with path
        self.file_handler = None
        self.file_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - [%(funcName)s:%(lineno)d] - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
    
    def initialize_file_logging(self, log_dir):
        """Initialize file logging"""
        self.log_dir = log_dir
        if not os.path.exists(log_dir):
            os.makedirs(log_dir)
        
        # Remove existing file handler
        if self.file_handler:
            self.logger.removeHandler(self.file_handler)
        
        # Create new file handler
        log_file = os.path.join(
            log_dir,
            f"urban_address_manager_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
        )
        
        self.file_handler = logging.FileHandler(log_file, encoding='utf-8')
        self.file_handler.setLevel(logging.DEBUG)
        self.file_handler.setFormatter(self.file_formatter)
        self.logger.addHandler(self.file_handler)
        
        self.info(f"File logging initialized: {log_file}")
    
    def set_debug_mode(self, enabled):
        """Toggle debug mode"""
        self.debug_mode = enabled
        level = logging.DEBUG if enabled else logging.INFO
        for handler in self.logger.handlers:
            handler.setLevel(level)
        self.info(f"Debug mode: {'ENABLED' if enabled else 'DISABLED'}")
    
    def debug(self, message):
        """Log debug message"""
        if self.debug_mode:
            self.logger.debug(message)
            self._log_to_qgis(message, Qgis.Info)
    
    def info(self, message):
        """Log info message"""
        self.logger.info(message)
        self._log_to_qgis(message, Qgis.Info)
    
    def warning(self, message):
        """Log warning message"""
        self.logger.warning(message)
        self._log_to_qgis(message, Qgis.Warning)
    
    def error(self, message, exception=None):
        """Log error message"""
        if exception:
            self.logger.error(message, exc_info=True)
        else:
            self.logger.error(message)
        self._log_to_qgis(message, Qgis.Critical)
    
    def critical(self, message, exception=None):
        """Log critical message"""
        if exception:
            self.logger.critical(message, exc_info=True)
        else:
            self.logger.critical(message)
        self._log_to_qgis(message, Qgis.Critical)
    
    def _log_to_qgis(self, message, level):
        """Send message to QGIS message log"""
        QgsMessageLog.logMessage(message, 'Urban Address Manager', level)
    
    def start_operation(self, operation_name):
        """Log operation start"""
        self.info(f"[START] {operation_name}")
        return OperationTimer(operation_name, self)
    
    def get_log_file_path(self):
        """Get path to current log file"""
        if self.file_handler:
            return self.file_handler.baseFilename
        return None


class OperationTimer:
    """Context manager for operation timing"""
    
    def __init__(self, operation_name, logger):
        self.operation_name = operation_name
        self.logger = logger
        self.start_time = None
    
    def __enter__(self):
        import time
        self.start_time = time.time()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        import time
        duration = time.time() - self.start_time
        
        if exc_type:
            self.logger.error(f"[FAILED] {self.operation_name} - Duration: {duration:.2f}s - Error: {exc_val}")
        else:
            self.logger.info(f"[COMPLETED] {self.operation_name} - Duration: {duration:.2f}s")
        
        return False


class PerformanceMonitor:
    """Monitor and log performance metrics"""
    
    def __init__(self, logger):
        self.logger = logger
        self.metrics = {}
    
    def record_metric(self, name, value, unit='ms'):
        """Record a performance metric"""
        if name not in self.metrics:
            self.metrics[name] = []
        self.metrics[name].append(value)
        self.logger.debug(f"Metric: {name} = {value}{unit}")
    
    def get_average(self, name):
        """Get average value for a metric"""
        if name in self.metrics and self.metrics[name]:
            return sum(self.metrics[name]) / len(self.metrics[name])
        return 0
    
    def report(self):
        """Generate performance report"""
        report = "\n=== Performance Report ===\n"
        for name, values in self.metrics.items():
            if values:
                avg = sum(values) / len(values)
                min_val = min(values)
                max_val = max(values)
                report += f"{name}:\n"
                report += f"  Average: {avg:.2f}ms\n"
                report += f"  Min: {min_val:.2f}ms, Max: {max_val:.2f}ms\n"
        return report


# Singleton instance
_logger = PluginLogger()


def get_logger():
    """Get the plugin logger instance"""
    return _logger
