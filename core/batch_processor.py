"""
Batch processing and progress management system
"""
from typing import List, Callable, Any, Dict, Optional
from dataclasses import dataclass
from enum import Enum
from datetime import datetime
import threading
from queue import Queue, Empty
from .logger import get_logger


class OperationStatus(Enum):
    """Status of an operation"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class BatchOperation:
    """Represents a single operation in a batch"""
    id: str
    name: str
    data: Any
    operation: Callable
    status: OperationStatus = OperationStatus.PENDING
    progress: int = 0  # 0-100
    result: Any = None
    error: str = None
    start_time: datetime = None
    end_time: datetime = None


class ProgressTracker:
    """Track and report operation progress"""
    
    def __init__(self):
        self.logger = get_logger()
        self.total = 0
        self.current = 0
        self.current_operation = None
        self.callbacks: List[Callable] = []
    
    def set_total(self, total: int):
        """Set total items to process"""
        self.total = total
        self.current = 0
    
    def add_callback(self, callback: Callable):
        """Register a callback for progress updates"""
        self.callbacks.append(callback)
    
    def update(self, increment: int = 1, operation_name: str = None, details: str = None):
        """Update progress"""
        self.current += increment
        self.current_operation = operation_name
        
        progress_percent = (self.current / self.total * 100) if self.total > 0 else 0
        
        # Call all registered callbacks
        for callback in self.callbacks:
            try:
                callback({
                    'current': self.current,
                    'total': self.total,
                    'percent': progress_percent,
                    'operation': operation_name,
                    'details': details
                })
            except Exception as e:
                self.logger.error(f"Error in progress callback: {str(e)}", exception=e)
    
    def reset(self):
        """Reset progress"""
        self.current = 0
        self.total = 0
        self.current_operation = None
    
    def get_stats(self) -> Dict:
        """Get progress statistics"""
        return {
            'current': self.current,
            'total': self.total,
            'percent': (self.current / self.total * 100) if self.total > 0 else 0,
            'remaining': self.total - self.current,
            'current_operation': self.current_operation
        }


class BatchProcessor:
    """Process operations in batches with progress tracking"""
    
    def __init__(self, batch_size: int = 100, max_workers: int = 1):
        """
        Initialize batch processor
        
        Args:
            batch_size: Number of items per batch
            max_workers: Number of parallel workers (1 = sequential)
        """
        self.logger = get_logger()
        self.batch_size = batch_size
        self.max_workers = max_workers
        self.operations: List[BatchOperation] = []
        self.progress = ProgressTracker()
        self.cancelled = False
    
    def add_operation(self, op_id: str, name: str, data: Any, operation: Callable):
        """Add operation to batch"""
        batch_op = BatchOperation(
            id=op_id,
            name=name,
            data=data,
            operation=operation
        )
        self.operations.append(batch_op)
    
    def add_progress_callback(self, callback: Callable):
        """Add callback for progress updates"""
        self.progress.add_callback(callback)
    
    def process(self, on_operation_start: Optional[Callable] = None, 
                on_operation_complete: Optional[Callable] = None) -> Dict:
        """
        Process all operations in batches
        
        Returns:
            Dictionary with results and statistics
        """
        self.logger.info(f"Starting batch processing: {len(self.operations)} operations")
        
        self.progress.set_total(len(self.operations))
        self.cancelled = False
        
        results = {
            'total': len(self.operations),
            'completed': 0,
            'failed': 0,
            'cancelled': 0,
            'operations': {},
            'errors': []
        }
        
        # Process operations
        for idx, operation in enumerate(self.operations):
            if self.cancelled:
                operation.status = OperationStatus.CANCELLED
                results['cancelled'] += 1
                continue
            
            try:
                operation.status = OperationStatus.RUNNING
                operation.start_time = datetime.now()
                
                if on_operation_start:
                    on_operation_start(operation)
                
                # Execute operation
                operation.result = operation.operation(operation.data, self.progress)
                operation.status = OperationStatus.COMPLETED
                operation.end_time = datetime.now()
                results['completed'] += 1
                
                if on_operation_complete:
                    on_operation_complete(operation, None)
                
                self.logger.debug(f"Operation completed: {operation.name}")
                
            except Exception as e:
                operation.status = OperationStatus.FAILED
                operation.error = str(e)
                operation.end_time = datetime.now()
                results['failed'] += 1
                results['errors'].append({
                    'operation': operation.name,
                    'error': str(e)
                })
                
                if on_operation_complete:
                    on_operation_complete(operation, e)
                
                self.logger.error(f"Operation failed: {operation.name} - {str(e)}")
            
            finally:
                # Update progress
                self.progress.update(operation_name=operation.name)
                results['operations'][operation.id] = {
                    'status': operation.status.value,
                    'result': operation.result,
                    'error': operation.error,
                    'duration': (operation.end_time - operation.start_time).total_seconds() if operation.end_time else None
                }
        
        self.logger.info(f"Batch processing complete: {results['completed']} completed, {results['failed']} failed")
        return results
    
    def cancel(self):
        """Cancel batch processing"""
        self.cancelled = True
        self.logger.warning("Batch processing cancelled")
    
    def clear(self):
        """Clear all operations"""
        self.operations.clear()
        self.progress.reset()
    
    def get_stats(self) -> Dict:
        """Get batch statistics"""
        return {
            'total_operations': len(self.operations),
            'completed': sum(1 for op in self.operations if op.status == OperationStatus.COMPLETED),
            'failed': sum(1 for op in self.operations if op.status == OperationStatus.FAILED),
            'pending': sum(1 for op in self.operations if op.status == OperationStatus.PENDING),
            'progress': self.progress.get_stats()
        }


class ParallelBatchProcessor(BatchProcessor):
    """Process operations in parallel batches"""
    
    def __init__(self, batch_size: int = 100, max_workers: int = 4):
        super().__init__(batch_size, max_workers)
        self.worker_threads: List[threading.Thread] = []
        self.work_queue: Queue = Queue()
    
    def process(self, on_operation_start: Optional[Callable] = None,
                on_operation_complete: Optional[Callable] = None) -> Dict:
        """Process operations in parallel"""
        self.logger.info(f"Starting parallel batch processing with {self.max_workers} workers")
        
        self.progress.set_total(len(self.operations))
        self.cancelled = False
        
        results = {
            'total': len(self.operations),
            'completed': 0,
            'failed': 0,
            'cancelled': 0,
            'operations': {},
            'errors': []
        }
        
        # Queue all operations
        for operation in self.operations:
            self.work_queue.put(operation)
        
        # Create worker threads
        self.worker_threads = []
        for _ in range(self.max_workers):
            thread = threading.Thread(
                target=self._worker,
                args=(on_operation_start, on_operation_complete, results),
                daemon=False
            )
            thread.start()
            self.worker_threads.append(thread)
        
        # Wait for all workers to complete
        for thread in self.worker_threads:
            thread.join()
        
        self.logger.info(f"Parallel processing complete: {results['completed']} completed, {results['failed']} failed")
        return results
    
    def _worker(self, on_operation_start: Callable, on_operation_complete: Callable, results: Dict):
        """Worker thread function"""
        while not self.cancelled:
            try:
                operation = self.work_queue.get(timeout=1)
            except Empty:
                break
            
            try:
                operation.status = OperationStatus.RUNNING
                operation.start_time = datetime.now()
                
                if on_operation_start:
                    on_operation_start(operation)
                
                # Execute operation
                operation.result = operation.operation(operation.data, self.progress)
                operation.status = OperationStatus.COMPLETED
                operation.end_time = datetime.now()
                results['completed'] += 1
                
                if on_operation_complete:
                    on_operation_complete(operation, None)
                
            except Exception as e:
                operation.status = OperationStatus.FAILED
                operation.error = str(e)
                operation.end_time = datetime.now()
                results['failed'] += 1
                results['errors'].append({
                    'operation': operation.name,
                    'error': str(e)
                })
                
                if on_operation_complete:
                    on_operation_complete(operation, e)
            
            finally:
                self.progress.update(operation_name=operation.name)
                results['operations'][operation.id] = {
                    'status': operation.status.value,
                    'result': operation.result,
                    'error': operation.error,
                    'duration': (operation.end_time - operation.start_time).total_seconds() if operation.end_time else None
                }
                self.work_queue.task_done()
