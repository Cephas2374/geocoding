"""
Test module to verify all improvements work correctly
"""
import sys
import os

def test_imports():
    """Test that all new modules can be imported"""
    print("Testing imports...")
    
    try:
        from core.logger import get_logger, OperationTimer, PerformanceMonitor
        print("✓ Logger module imported")
    except ImportError as e:
        print(f"✗ Logger import failed: {e}")
        return False
    
    try:
        from core.cache_manager import get_cache_manager, Cache, SpatialIndexCache, DEMCache, GraphCache
        print("✓ Cache manager module imported")
    except ImportError as e:
        print(f"✗ Cache manager import failed: {e}")
        return False
    
    try:
        from core.undo_redo import UndoRedoStack, AddressEditTracker, PropertyChangeAction
        print("✓ Undo/Redo module imported")
    except ImportError as e:
        print(f"✗ Undo/Redo import failed: {e}")
        return False
    
    try:
        from core.batch_processor import BatchProcessor, ParallelBatchProcessor, ProgressTracker
        print("✓ Batch processor module imported")
    except ImportError as e:
        print(f"✗ Batch processor import failed: {e}")
        return False
    
    try:
        from core.format_converter import get_format_converter, get_wfs_connector, get_kml_exporter
        print("✓ Format converter module imported")
    except ImportError as e:
        print(f"✗ Format converter import failed: {e}")
        return False
    
    try:
        from core.settings_manager import get_settings_manager, SettingsManager, ConfigurationDialog
        print("✓ Settings manager module imported")
    except ImportError as e:
        print(f"✗ Settings manager import failed: {e}")
        return False
    
    try:
        from utils.validation import AddressValidator, DataQualityReport, DuplicateDetector
        print("✓ Validation module imported")
    except ImportError as e:
        print(f"✗ Validation import failed: {e}")
        return False
    
    try:
        from core.database_manager import DatabaseManager
        print("✓ Database manager (updated) imported")
    except ImportError as e:
        print(f"✗ Database manager import failed: {e}")
        return False
    
    return True


def test_logger_functionality():
    """Test logger basic functionality"""
    print("\nTesting logger...")
    
    try:
        from core.logger import get_logger, OperationTimer
        
        logger = get_logger()
        logger.set_debug_mode(False)
        
        logger.info("Test info message")
        logger.warning("Test warning message")
        logger.debug("This debug should not appear")
        
        print("✓ Logger works correctly")
        return True
    except Exception as e:
        print(f"✗ Logger test failed: {e}")
        return False


def test_cache_functionality():
    """Test cache basic functionality"""
    print("\nTesting cache...")
    
    try:
        from core.cache_manager import get_cache_manager
        
        cache = get_cache_manager()
        
        # Test general cache
        cache.general_cache.put('test_key', 'test_value')
        value = cache.general_cache.get('test_key')
        assert value == 'test_value', "Cache get/put failed"
        
        # Test invalidation
        cache.invalidate('test_*')
        
        print("✓ Cache works correctly")
        return True
    except Exception as e:
        print(f"✗ Cache test failed: {e}")
        return False


def test_undo_redo_functionality():
    """Test undo/redo functionality"""
    print("\nTesting undo/redo...")
    
    try:
        from core.undo_redo import UndoRedoStack, PropertyChangeAction
        
        # Create a simple object
        class TestObj:
            value = 0
        
        obj = TestObj()
        stack = UndoRedoStack()
        
        # Create and execute action
        action = PropertyChangeAction(obj, 'value', 0, 42)
        stack.do(action)
        
        assert obj.value == 42, "Action execution failed"
        assert stack.can_undo(), "Undo should be available"
        
        # Undo
        stack.undo()
        assert obj.value == 0, "Undo failed"
        
        # Redo
        stack.redo()
        assert obj.value == 42, "Redo failed"
        
        print("✓ Undo/Redo works correctly")
        return True
    except Exception as e:
        print(f"✗ Undo/Redo test failed: {e}")
        return False


def test_batch_processor_functionality():
    """Test batch processor"""
    print("\nTesting batch processor...")
    
    try:
        from core.batch_processor import BatchProcessor
        
        processor = BatchProcessor(batch_size=5)
        
        # Add test operations
        def simple_op(data, progress):
            progress.update(operation_name=f"Process {data}")
            return data * 2
        
        for i in range(3):
            processor.add_operation(f"op_{i}", f"Operation {i}", i, simple_op)
        
        # Process
        results = processor.process()
        
        assert results['completed'] == 3, "Processing failed"
        assert results['failed'] == 0, "Unexpected failures"
        
        print("✓ Batch processor works correctly")
        return True
    except Exception as e:
        print(f"✗ Batch processor test failed: {e}")
        return False


def test_validation_functionality():
    """Test validation module"""
    print("\nTesting validation...")
    
    try:
        from utils.validation import validate_house_number, validate_postal_code, validate_street_name
        
        # Test house number
        valid, msg = validate_house_number("123A", country="US")
        assert valid, f"Valid house number failed: {msg}"
        
        # Test postal code
        valid, msg = validate_postal_code("12345", country="US")
        assert valid, f"Valid postal code failed: {msg}"
        
        # Test street name
        valid, msg = validate_street_name("Main Street")
        assert valid, f"Valid street name failed: {msg}"
        
        print("✓ Validation works correctly")
        return True
    except Exception as e:
        print(f"✗ Validation test failed: {e}")
        return False


def test_settings_functionality():
    """Test settings manager"""
    print("\nTesting settings manager...")
    
    try:
        from core.settings_manager import get_settings_manager
        
        settings = get_settings_manager()
        
        # Get a value
        country = settings.get_value('validation_country')
        assert country is not None, "Settings get failed"
        
        # Set a value
        settings.set_value('validation_country', 'UK')
        assert settings.get_value('validation_country') == 'UK', "Settings set failed"
        
        # Reset
        settings.set_value('validation_country', 'US')
        
        print("✓ Settings manager works correctly")
        return True
    except Exception as e:
        print(f"✗ Settings manager test failed: {e}")
        return False


def run_all_tests():
    """Run all tests"""
    print("=" * 60)
    print("Urban Address Manager - Improvements Testing")
    print("=" * 60)
    
    all_passed = True
    
    # Import test
    if not test_imports():
        all_passed = False
    
    # Functionality tests
    if not test_logger_functionality():
        all_passed = False
    
    if not test_cache_functionality():
        all_passed = False
    
    if not test_undo_redo_functionality():
        all_passed = False
    
    if not test_batch_processor_functionality():
        all_passed = False
    
    if not test_validation_functionality():
        all_passed = False
    
    if not test_settings_functionality():
        all_passed = False
    
    print("\n" + "=" * 60)
    if all_passed:
        print("✓ ALL TESTS PASSED!")
    else:
        print("✗ Some tests failed")
    print("=" * 60)
    
    return all_passed


if __name__ == '__main__':
    success = run_all_tests()
    sys.exit(0 if success else 1)
