"""
Configuration and Settings Manager UI
"""
from qgis.PyQt import QtWidgets, QtCore
from qgis.PyQt.QtCore import Qt, QSettings, pyqtSignal
from qgis.PyQt.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
                                  QLineEdit, QSpinBox, QDoubleSpinBox, QCheckBox,
                                  QComboBox, QPushButton, QTabWidget, QWidget,
                                  QGroupBox, QTableWidget, QTableWidgetItem, QMessageBox,
                                  QFileDialog, QFormLayout, QListWidget, QListWidgetItem)
from qgis.PyQt.QtGui import QFont
from .logger import get_logger


class SettingsManager:
    """Centralized settings management"""
    
    SETTINGS_KEYS = {
        'max_building_road_distance': ('int', 100),
        'dem_interpolation_method': ('str', 'linear'),
        'validation_country': ('str', 'US'),
        'enable_debug_logging': ('bool', False),
        'cache_enabled': ('bool', True),
        'batch_size': ('int', 100),
        'address_format': ('str', '{number} {street}, {postal_code}'),
        'auto_validate': ('bool', True),
        'export_crs': ('str', 'EPSG:4326'),
        'log_directory': ('str', ''),
    }
    
    def __init__(self):
        self.logger = get_logger()
        self.settings = QSettings('UrbanAddressManager', 'Plugin')
        self._load_defaults()
    
    def _load_defaults(self):
        """Load default settings if not already set"""
        for key, (dtype, default) in self.SETTINGS_KEYS.items():
            if not self.settings.contains(key):
                self.set_value(key, default)
    
    def get_value(self, key: str, dtype: str = None):
        """Get a setting value"""
        if key not in self.SETTINGS_KEYS:
            self.logger.warning(f"Unknown setting: {key}")
            return None
        
        if dtype is None:
            dtype, default = self.SETTINGS_KEYS[key]
        
        if dtype == 'int':
            return self.settings.value(key, type=int)
        elif dtype == 'float':
            return self.settings.value(key, type=float)
        elif dtype == 'bool':
            return self.settings.value(key, type=bool)
        else:  # str
            return self.settings.value(key, type=str)
    
    def set_value(self, key: str, value):
        """Set a setting value"""
        if key not in self.SETTINGS_KEYS:
            self.logger.warning(f"Unknown setting: {key}")
            return
        
        self.settings.setValue(key, value)
    
    def get_all_settings(self) -> dict:
        """Get all settings as dictionary"""
        result = {}
        for key in self.SETTINGS_KEYS.keys():
            result[key] = self.get_value(key)
        return result
    
    def reset_to_defaults(self):
        """Reset all settings to defaults"""
        for key, (dtype, default) in self.SETTINGS_KEYS.items():
            self.set_value(key, default)
        self.logger.info("Settings reset to defaults")


class ConfigurationDialog(QDialog):
    """Configuration dialog for plugin settings"""
    
    settings_changed = pyqtSignal()
    
    def __init__(self, settings_manager: SettingsManager, parent=None):
        super().__init__(parent)
        self.settings_mgr = settings_manager
        self.logger = get_logger()
        self.setup_ui()
        self.load_settings()
    
    def setup_ui(self):
        """Setup configuration UI"""
        self.setWindowTitle("Urban Address Manager - Settings")
        self.resize(600, 500)
        
        main_layout = QVBoxLayout()
        
        # Tab widget
        tabs = QTabWidget()
        
        # General Tab
        general_tab = self.create_general_tab()
        tabs.addTab(general_tab, "General")
        
        # Validation Tab
        validation_tab = self.create_validation_tab()
        tabs.addTab(validation_tab, "Validation")
        
        # Processing Tab
        processing_tab = self.create_processing_tab()
        tabs.addTab(processing_tab, "Processing")
        
        # Export Tab
        export_tab = self.create_export_tab()
        tabs.addTab(export_tab, "Export")
        
        main_layout.addWidget(tabs)
        
        # Buttons
        button_layout = QHBoxLayout()
        
        apply_btn = QPushButton("Apply")
        apply_btn.clicked.connect(self.apply_settings)
        button_layout.addWidget(apply_btn)
        
        reset_btn = QPushButton("Reset to Defaults")
        reset_btn.clicked.connect(self.reset_settings)
        button_layout.addWidget(reset_btn)
        
        ok_btn = QPushButton("OK")
        ok_btn.clicked.connect(self.accept)
        button_layout.addWidget(ok_btn)
        
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(cancel_btn)
        
        main_layout.addLayout(button_layout)
        self.setLayout(main_layout)
    
    def create_general_tab(self) -> QWidget:
        """Create general settings tab"""
        widget = QWidget()
        layout = QFormLayout()
        
        # Debug logging
        self.debug_checkbox = QCheckBox()
        layout.addRow("Enable Debug Logging:", self.debug_checkbox)
        
        # Cache enabled
        self.cache_checkbox = QCheckBox()
        layout.addRow("Enable Caching:", self.cache_checkbox)
        
        # Log directory
        log_layout = QHBoxLayout()
        self.log_dir_input = QLineEdit()
        log_browse_btn = QPushButton("Browse...")
        log_browse_btn.clicked.connect(self.browse_log_dir)
        log_layout.addWidget(self.log_dir_input)
        log_layout.addWidget(log_browse_btn)
        layout.addRow("Log Directory:", log_layout)
        
        widget.setLayout(layout)
        return widget
    
    def create_validation_tab(self) -> QWidget:
        """Create validation settings tab"""
        widget = QWidget()
        layout = QFormLayout()
        
        # Validation country
        self.country_combo = QComboBox()
        self.country_combo.addItems(['US', 'UK', 'CA', 'DE', 'FR', 'IT', 'ES', 'AU', 'JP', 'CN'])
        layout.addRow("Validation Country:", self.country_combo)
        
        # Auto-validate
        self.auto_validate_checkbox = QCheckBox()
        layout.addRow("Auto-validate on Import:", self.auto_validate_checkbox)
        
        # Max distance
        self.max_distance_spin = QDoubleSpinBox()
        self.max_distance_spin.setRange(0, 10000)
        self.max_distance_spin.setSuffix(" meters")
        layout.addRow("Max Building-Road Distance:", self.max_distance_spin)
        
        # Address format
        self.address_format_input = QLineEdit()
        self.address_format_input.setPlaceholderText("{number} {street}, {postal_code}")
        layout.addRow("Address Format Template:", self.address_format_input)
        
        widget.setLayout(layout)
        return widget
    
    def create_processing_tab(self) -> QWidget:
        """Create processing settings tab"""
        widget = QWidget()
        layout = QFormLayout()
        
        # Batch size
        self.batch_size_spin = QSpinBox()
        self.batch_size_spin.setRange(10, 10000)
        layout.addRow("Batch Size:", self.batch_size_spin)
        
        # DEM interpolation
        self.dem_method_combo = QComboBox()
        self.dem_method_combo.addItems(['nearest', 'linear', 'cubic'])
        layout.addRow("DEM Interpolation Method:", self.dem_method_combo)
        
        widget.setLayout(layout)
        return widget
    
    def create_export_tab(self) -> QWidget:
        """Create export settings tab"""
        widget = QWidget()
        layout = QFormLayout()
        
        # Export CRS
        self.export_crs_input = QLineEdit()
        self.export_crs_input.setPlaceholderText("EPSG:4326")
        layout.addRow("Default Export CRS:", self.export_crs_input)
        
        # Export format
        self.export_format_combo = QComboBox()
        self.export_format_combo.addItems(['GeoJSON', 'Shapefile', 'GeoPackage', 'KML'])
        layout.addRow("Default Export Format:", self.export_format_combo)
        
        widget.setLayout(layout)
        return widget
    
    def load_settings(self):
        """Load current settings into UI"""
        self.debug_checkbox.setChecked(self.settings_mgr.get_value('enable_debug_logging'))
        self.cache_checkbox.setChecked(self.settings_mgr.get_value('cache_enabled'))
        self.log_dir_input.setText(self.settings_mgr.get_value('log_directory') or '')
        
        self.country_combo.setCurrentText(self.settings_mgr.get_value('validation_country'))
        self.auto_validate_checkbox.setChecked(self.settings_mgr.get_value('auto_validate'))
        self.max_distance_spin.setValue(self.settings_mgr.get_value('max_building_road_distance'))
        self.address_format_input.setText(self.settings_mgr.get_value('address_format'))
        
        self.batch_size_spin.setValue(self.settings_mgr.get_value('batch_size'))
        self.dem_method_combo.setCurrentText(self.settings_mgr.get_value('dem_interpolation_method'))
        
        self.export_crs_input.setText(self.settings_mgr.get_value('export_crs'))
    
    def apply_settings(self):
        """Apply settings"""
        self.settings_mgr.set_value('enable_debug_logging', self.debug_checkbox.isChecked())
        self.settings_mgr.set_value('cache_enabled', self.cache_checkbox.isChecked())
        self.settings_mgr.set_value('log_directory', self.log_dir_input.text())
        
        self.settings_mgr.set_value('validation_country', self.country_combo.currentText())
        self.settings_mgr.set_value('auto_validate', self.auto_validate_checkbox.isChecked())
        self.settings_mgr.set_value('max_building_road_distance', int(self.max_distance_spin.value()))
        self.settings_mgr.set_value('address_format', self.address_format_input.text())
        
        self.settings_mgr.set_value('batch_size', self.batch_size_spin.value())
        self.settings_mgr.set_value('dem_interpolation_method', self.dem_method_combo.currentText())
        
        self.settings_mgr.set_value('export_crs', self.export_crs_input.text())
        
        self.logger.info("Settings applied")
        self.settings_changed.emit()
        QMessageBox.information(self, "Success", "Settings have been applied")
    
    def reset_settings(self):
        """Reset to default settings"""
        reply = QMessageBox.question(
            self, "Reset Settings",
            "Are you sure you want to reset all settings to defaults?",
            QMessageBox.Yes | QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            self.settings_mgr.reset_to_defaults()
            self.load_settings()
            self.logger.info("Settings reset to defaults")
    
    def browse_log_dir(self):
        """Browse for log directory"""
        directory = QFileDialog.getExistingDirectory(self, "Select Log Directory")
        if directory:
            self.log_dir_input.setText(directory)


# Singleton instance
_settings_manager = None


def get_settings_manager() -> SettingsManager:
    """Get or create settings manager"""
    global _settings_manager
    if _settings_manager is None:
        _settings_manager = SettingsManager()
    return _settings_manager
