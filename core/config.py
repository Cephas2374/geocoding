"""
Configuration management for Urban Address Manager
"""
import os
import json
from qgis.PyQt.QtCore import QSettings


class Config:
    """Configuration manager"""
    
    def __init__(self):
        """Initialize configuration"""
        self.settings = QSettings('UrbanPlanning', 'AddressManager')
        self.plugin_dir = os.path.dirname(os.path.dirname(__file__))
        self.data_dir = os.path.join(self.plugin_dir, 'data')
        
        # Ensure data directory exists
        if not os.path.exists(self.data_dir):
            os.makedirs(self.data_dir)
        
        # Default configuration
        self.defaults = {
            # Database
            'db_path': os.path.join(self.data_dir, 'urban_addresses.db'),
            
            # Topology correction
            'snap_tolerance': 0.0001,
            'angle_tolerance': 15,
            
            # Address assignment
            'max_building_road_distance': 100.0,
            'default_floor_height': 3.0,
            'basement_slope_threshold': 2.0,
            
            # Numbering
            'start_number_odd': 1,
            'start_number_even': 2,
            'number_increment': 2,
            
            # Quality thresholds
            'min_topology_quality': 80.0,
            'max_duplicate_addresses': 10,
            
            # Export
            'default_export_format': 'geojson',
            'include_geometry': True
        }
    
    def get(self, key, default=None):
        """Get configuration value"""
        # Check QSettings first
        value = self.settings.value(f'config/{key}')
        
        if value is not None:
            return value
        
        # Fall back to defaults
        return self.defaults.get(key, default)
    
    def set(self, key, value):
        """Set configuration value"""
        self.settings.setValue(f'config/{key}', value)
    
    def get_db_path(self):
        """Get database path"""
        return self.get('db_path')
    
    def get_all(self):
        """Get all configuration as dictionary"""
        config = self.defaults.copy()
        
        # Override with saved settings
        for key in self.defaults.keys():
            value = self.settings.value(f'config/{key}')
            if value is not None:
                config[key] = value
        
        return config
    
    def reset_to_defaults(self):
        """Reset all configuration to defaults"""
        for key in self.defaults.keys():
            self.settings.remove(f'config/{key}')
    
    def export_config(self, file_path):
        """Export configuration to JSON file"""
        config = self.get_all()
        
        with open(file_path, 'w') as f:
            json.dump(config, f, indent=2)
    
    def import_config(self, file_path):
        """Import configuration from JSON file"""
        with open(file_path, 'r') as f:
            config = json.load(f)
        
        for key, value in config.items():
            if key in self.defaults:
                self.set(key, value)
