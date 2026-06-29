"""
Test suite for Urban Address Manager
Run with: python -m pytest test_plugin.py
"""

import pytest
import geopandas as gpd
from shapely.geometry import Polygon, LineString, Point
import tempfile
import os

# Import modules to test
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from core.topology_corrector import TopologyCorrector
from core.address_assigner import AddressAssigner
from core.database_manager import DatabaseManager
from utils import validation


class TestTopologyCorrector:
    """Test topology correction functionality"""
    
    def test_remove_duplicates(self):
        """Test duplicate removal"""
        # Create test data with duplicates
        roads = [
            LineString([(0, 0), (10, 0)]),
            LineString([(0, 0), (10, 0)]),  # Duplicate
            LineString([(0, 10), (10, 10)])
        ]
        
        roads_gdf = gpd.GeoDataFrame(geometry=roads, crs='EPSG:32633')
        
        corrector = TopologyCorrector()
        corrected = corrector._remove_duplicates(roads_gdf)
        
        assert len(corrected) == 2, "Should remove 1 duplicate"
    
    def test_quality_score(self):
        """Test quality score calculation"""
        # Create simple network
        roads = [
            LineString([(0, 0), (10, 0)]),
            LineString([(10, 0), (20, 0)])
        ]
        
        roads_gdf = gpd.GeoDataFrame(
            {'name': ['Road1', 'Road2']},
            geometry=roads,
            crs='EPSG:32633'
        )
        
        corrector = TopologyCorrector()
        score = corrector._calculate_quality_score(roads_gdf)
        
        assert 0 <= score <= 100, "Score should be between 0 and 100"
        assert score > 50, "Simple connected network should have decent score"


class TestAddressAssigner:
    """Test address assignment functionality"""
    
    def setup_method(self):
        """Setup test data"""
        # Create test buildings
        self.buildings = gpd.GeoDataFrame(
            geometry=[
                Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]),
                Polygon([(10, 0), (10, 5), (15, 5), (15, 0)]),
                Polygon([(20, 0), (20, 5), (25, 5), (25, 0)])
            ],
            crs='EPSG:32633'
        )
        
        # Create test roads
        self.roads = gpd.GeoDataFrame(
            {'name': ['Main Street']},
            geometry=[LineString([(0, -2), (30, -2)])],
            crs='EPSG:32633'
        )
        
        self.config = {'max_building_road_distance': 100}
    
    def test_assign_nearest_roads(self):
        """Test nearest road assignment"""
        assigner = AddressAssigner(self.config)
        
        result = assigner._assign_nearest_roads(self.buildings, self.roads)
        
        assert 'road_id' in result.columns, "Should add road_id column"
        assert 'street_name' in result.columns, "Should add street_name column"
        assert all(result['street_name'] == 'Main Street'), "All should be on Main Street"
    
    def test_assign_house_numbers(self):
        """Test house number assignment"""
        assigner = AddressAssigner(self.config)
        
        # First assign roads
        buildings = assigner._assign_nearest_roads(self.buildings, self.roads)
        buildings = assigner._calculate_entrance_points(buildings, self.roads)
        
        # Then assign numbers
        result = assigner._assign_house_numbers(buildings, self.roads)
        
        assert 'house_number' in result.columns, "Should add house_number column"
        assert all(result['house_number'] > 0), "All should have positive numbers"
        
        # Check sequential numbering
        numbers = sorted(result['house_number'].tolist())
        assert numbers == [1, 3, 5] or numbers == [2, 4, 6], "Should be sequential odd or even"
    
    def test_address_quality_check(self):
        """Test quality check"""
        assigner = AddressAssigner(self.config)
        
        # Create mock addressed buildings
        buildings = self.buildings.copy()
        buildings['full_address'] = ['1 Main St', '2 Main St', None]
        buildings['too_far'] = [False, False, True]
        
        stats = assigner._quality_check(buildings)
        
        assert stats['total'] == 3
        assert stats['addressed'] == 2
        assert stats['unaddressed'] == 1
        assert stats['too_far'] == 1


class TestDatabaseManager:
    """Test database functionality"""
    
    def setup_method(self):
        """Setup test database"""
        # Use temporary file
        self.db_file = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        self.db_file.close()
        self.db_path = self.db_file.name
        
        self.db = DatabaseManager(self.db_path)
    
    def teardown_method(self):
        """Cleanup test database"""
        if os.path.exists(self.db_path):
            os.unlink(self.db_path)
    
    def test_save_and_retrieve_buildings(self):
        """Test saving and retrieving buildings"""
        buildings = gpd.GeoDataFrame(
            {'height': [10, 20], 'floors': [3, 6]},
            geometry=[
                Polygon([(0, 0), (0, 5), (5, 5), (5, 0)]),
                Polygon([(10, 0), (10, 5), (15, 5), (15, 0)])
            ],
            crs='EPSG:32633'
        )
        
        count = self.db.save_buildings(buildings)
        
        assert count == 2, "Should save 2 buildings"
        
        stats = self.db.get_statistics()
        assert stats['total_buildings'] == 2
    
    def test_audit_log(self):
        """Test audit logging"""
        buildings = gpd.GeoDataFrame(
            {'height': [10]},
            geometry=[Polygon([(0, 0), (0, 5), (5, 5), (5, 0)])],
            crs='EPSG:32633'
        )
        
        self.db.save_buildings(buildings, user='test_user')
        
        logs = self.db.get_audit_log(limit=10)
        
        assert len(logs) > 0, "Should have audit log entries"
        assert logs[0].user == 'test_user', "Should record user"


class TestValidation:
    """Test validation utilities"""
    
    def test_validate_house_number(self):
        """Test house number validation"""
        # Valid
        assert validation.validate_house_number(123)[0] == True
        assert validation.validate_house_number('456')[0] == True
        assert validation.validate_house_number('123A')[0] == True
        
        # Invalid
        assert validation.validate_house_number('')[0] == False
        assert validation.validate_house_number('ABC')[0] == False
        assert validation.validate_house_number('123AB')[0] == False
    
    def test_validate_postal_code(self):
        """Test postal code validation"""
        # US format
        assert validation.validate_postal_code('12345', 'US')[0] == True
        assert validation.validate_postal_code('12345-6789', 'US')[0] == True
        assert validation.validate_postal_code('ABCDE', 'US')[0] == False
        
        # Generic format
        assert validation.validate_postal_code('ABC123', 'generic')[0] == True
    
    def test_validate_street_name(self):
        """Test street name validation"""
        # Valid
        assert validation.validate_street_name('Main Street')[0] == True
        assert validation.validate_street_name('Oak Avenue')[0] == True
        
        # Invalid
        assert validation.validate_street_name('')[0] == False
        assert validation.validate_street_name('A')[0] == False
        assert validation.validate_street_name('A' * 250)[0] == False
    
    def test_check_numbering_gaps(self):
        """Test gap detection in house numbering"""
        # Create mock addresses
        class MockAddress:
            def __init__(self, number):
                self.house_number = number
        
        addresses = [
            MockAddress(1),
            MockAddress(3),
            MockAddress(7),  # Gap: missing 5
            MockAddress(9)
        ]
        
        gaps = validation.check_numbering_gaps(addresses, side='left')
        
        assert len(gaps) > 0, "Should detect gap"
        assert 5 in gaps[0]['missing_numbers'], "Should identify missing number 5"


def run_all_tests():
    """Run all tests manually"""
    print("Running Urban Address Manager Tests...")
    print("=" * 60)
    
    # Run pytest
    exit_code = pytest.main([__file__, '-v'])
    
    return exit_code


if __name__ == '__main__':
    run_all_tests()
