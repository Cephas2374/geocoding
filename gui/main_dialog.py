"""
Main dialog for Urban Address Manager
"""
from qgis.PyQt import QtWidgets, uic
from qgis.PyQt.QtCore import Qt, pyqtSignal, QSettings
from qgis.PyQt.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QPushButton,
                                  QLabel, QComboBox, QTableWidget, QTableWidgetItem,
                                  QTabWidget, QWidget, QGroupBox, QLineEdit,
                                  QTextEdit, QProgressBar, QMessageBox, QFileDialog,
                                  QCheckBox, QSpinBox, QDoubleSpinBox)
from qgis.PyQt.QtGui import QColor
from qgis.core import (QgsProject, QgsVectorLayer, QgsFeature, QgsGeometry,
                       QgsPointXY, QgsMessageLog, Qgis, QgsWkbTypes)
from qgis.gui import QgsMapToolEmitPoint, QgsRubberBand

import geopandas as gpd
from shapely.geometry import shape
import os

from ..core.topology_corrector import TopologyCorrector
from ..core.address_assigner import AddressAssigner
from ..core.external_db_connector import ExternalDatabaseConnector
from ..utils.layer_utils import LayerUtils


class UrbanAddressManagerDialog(QDialog):
    """Main dialog for the plugin"""
    
    closingPlugin = pyqtSignal()
    
    def __init__(self, iface, db_manager, config, parent=None):
        """Constructor"""
        super(UrbanAddressManagerDialog, self).__init__(parent)
        
        self.iface = iface
        self.db_manager = db_manager
        self.config = config
        self.layer_utils = LayerUtils(iface)
        self.external_db = ExternalDatabaseConnector()
        
        # Initialize UI
        self.setup_ui()
        
        # State variables
        self.buildings_layer = None
        self.roads_layer = None
        self.postal_zones_layer = None
        self.dem_path = None
        self.corrected_roads_gdf = None
        self.addressed_buildings_gdf = None
        self.external_db_connected = False
        
    def setup_ui(self):
        """Setup the user interface"""
        self.setWindowTitle("Urban Address Manager")
        self.resize(900, 700)
        
        # Main layout
        main_layout = QVBoxLayout()
        
        # Create tabs
        self.tabs = QTabWidget()
        
        # Tab 1: Data Input
        self.tab_input = self.create_input_tab()
        self.tabs.addTab(self.tab_input, "1. Data Input")
        
        # Tab 2: Topology Correction
        self.tab_topology = self.create_topology_tab()
        self.tabs.addTab(self.tab_topology, "2. Topology")
        
        # Tab 3: Address Assignment
        self.tab_address = self.create_address_tab()
        self.tabs.addTab(self.tab_address, "3. Addresses")
        
        # Tab 4: Manual Editing
        self.tab_edit = self.create_edit_tab()
        self.tabs.addTab(self.tab_edit, "4. Edit")
        
        # Tab 5: Database & Export
        self.tab_database = self.create_database_tab()
        self.tabs.addTab(self.tab_database, "5. Database")
        
        main_layout.addWidget(self.tabs)
        
        # Status bar
        self.status_label = QLabel("Ready")
        main_layout.addWidget(self.status_label)
        
        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        main_layout.addWidget(self.progress_bar)
        
        # Close button
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        self.close_button = QPushButton("Close")
        self.close_button.clicked.connect(self.close)
        button_layout.addWidget(self.close_button)
        
        main_layout.addLayout(button_layout)
        
        self.setLayout(main_layout)
    
    def create_input_tab(self):
        """Create data input tab"""
        tab = QWidget()
        layout = QVBoxLayout()
        
        # Buildings layer selection
        buildings_group = QGroupBox("Building Polygons")
        buildings_layout = QVBoxLayout()
        
        buildings_select_layout = QHBoxLayout()
        self.buildings_combo = QComboBox()
        self.refresh_buildings_btn = QPushButton("Refresh")
        self.refresh_buildings_btn.clicked.connect(self.refresh_layers)
        buildings_select_layout.addWidget(QLabel("Layer:"))
        buildings_select_layout.addWidget(self.buildings_combo, 1)
        buildings_select_layout.addWidget(self.refresh_buildings_btn)
        buildings_layout.addLayout(buildings_select_layout)
        
        buildings_group.setLayout(buildings_layout)
        layout.addWidget(buildings_group)
        
        # Roads layer selection
        roads_group = QGroupBox("Road Network")
        roads_layout = QVBoxLayout()
        
        roads_select_layout = QHBoxLayout()
        self.roads_combo = QComboBox()
        roads_select_layout.addWidget(QLabel("Layer:"))
        roads_select_layout.addWidget(self.roads_combo, 1)
        roads_layout.addLayout(roads_select_layout)
        
        roads_group.setLayout(roads_layout)
        layout.addWidget(roads_group)
        
        # Optional: Postal zones
        postal_group = QGroupBox("Postal Zones (Optional)")
        postal_layout = QVBoxLayout()
        
        postal_select_layout = QHBoxLayout()
        self.postal_combo = QComboBox()
        self.postal_combo.addItem("None")
        postal_select_layout.addWidget(QLabel("Layer:"))
        postal_select_layout.addWidget(self.postal_combo, 1)
        postal_layout.addLayout(postal_select_layout)
        
        postal_group.setLayout(postal_layout)
        layout.addWidget(postal_group)
        
        # Optional: DEM
        dem_group = QGroupBox("Digital Elevation Model (Optional)")
        dem_layout = QVBoxLayout()
        
        dem_select_layout = QHBoxLayout()
        self.dem_path_edit = QLineEdit()
        self.dem_browse_btn = QPushButton("Browse...")
        self.dem_browse_btn.clicked.connect(self.browse_dem)
        dem_select_layout.addWidget(QLabel("DEM File:"))
        dem_select_layout.addWidget(self.dem_path_edit, 1)
        dem_select_layout.addWidget(self.dem_browse_btn)
        dem_layout.addLayout(dem_select_layout)
        
        dem_group.setLayout(dem_layout)
        layout.addWidget(dem_group)
        
        # Load button
        load_layout = QHBoxLayout()
        load_layout.addStretch()
        self.load_data_btn = QPushButton("Load Data")
        self.load_data_btn.clicked.connect(self.load_data)
        load_layout.addWidget(self.load_data_btn)
        layout.addLayout(load_layout)
        
        layout.addStretch()
        tab.setLayout(layout)
        
        # Populate layers
        self.refresh_layers()
        
        return tab
    
    def create_topology_tab(self):
        """Create topology correction tab"""
        tab = QWidget()
        layout = QVBoxLayout()
        
        # Settings
        settings_group = QGroupBox("Topology Correction Settings")
        settings_layout = QVBoxLayout()
        
        snap_layout = QHBoxLayout()
        snap_layout.addWidget(QLabel("Snap Tolerance:"))
        self.snap_tolerance_spin = QDoubleSpinBox()
        self.snap_tolerance_spin.setDecimals(6)
        self.snap_tolerance_spin.setValue(0.0001)
        self.snap_tolerance_spin.setMaximum(1.0)
        snap_layout.addWidget(self.snap_tolerance_spin)
        snap_layout.addWidget(QLabel("(layer units)"))
        snap_layout.addStretch()
        settings_layout.addLayout(snap_layout)
        
        angle_layout = QHBoxLayout()
        angle_layout.addWidget(QLabel("Angle Tolerance:"))
        self.angle_tolerance_spin = QSpinBox()
        self.angle_tolerance_spin.setValue(15)
        self.angle_tolerance_spin.setMaximum(90)
        angle_layout.addWidget(self.angle_tolerance_spin)
        angle_layout.addWidget(QLabel("degrees"))
        angle_layout.addStretch()
        settings_layout.addLayout(angle_layout)
        
        settings_group.setLayout(settings_layout)
        layout.addWidget(settings_group)
        
        # Run correction button
        run_layout = QHBoxLayout()
        run_layout.addStretch()
        self.run_topology_btn = QPushButton("Correct Road Topology")
        self.run_topology_btn.clicked.connect(self.run_topology_correction)
        run_layout.addWidget(self.run_topology_btn)
        layout.addLayout(run_layout)
        
        # Results
        results_group = QGroupBox("Correction Results")
        results_layout = QVBoxLayout()
        
        self.topology_results_text = QTextEdit()
        self.topology_results_text.setReadOnly(True)
        results_layout.addWidget(self.topology_results_text)
        
        results_group.setLayout(results_layout)
        layout.addWidget(results_group)
        
        layout.addStretch()
        tab.setLayout(layout)
        
        return tab
    
    def create_address_tab(self):
        """Create address assignment tab"""
        tab = QWidget()
        layout = QVBoxLayout()
        
        # Settings
        settings_group = QGroupBox("Address Assignment Settings")
        settings_layout = QVBoxLayout()
        
        distance_layout = QHBoxLayout()
        distance_layout.addWidget(QLabel("Max Building-Road Distance:"))
        self.max_distance_spin = QDoubleSpinBox()
        self.max_distance_spin.setValue(100.0)
        self.max_distance_spin.setMaximum(1000.0)
        distance_layout.addWidget(self.max_distance_spin)
        distance_layout.addWidget(QLabel("meters"))
        distance_layout.addStretch()
        settings_layout.addLayout(distance_layout)
        
        settings_group.setLayout(settings_layout)
        layout.addWidget(settings_group)
        
        # Run assignment button
        run_layout = QHBoxLayout()
        run_layout.addStretch()
        self.run_address_btn = QPushButton("Assign Addresses")
        self.run_address_btn.clicked.connect(self.run_address_assignment)
        run_layout.addWidget(self.run_address_btn)
        layout.addLayout(run_layout)
        
        # Results
        results_group = QGroupBox("Assignment Results")
        results_layout = QVBoxLayout()
        
        self.address_results_text = QTextEdit()
        self.address_results_text.setReadOnly(True)
        results_layout.addWidget(self.address_results_text)
        
        results_group.setLayout(results_layout)
        layout.addWidget(results_group)
        
        # Preview button
        preview_layout = QHBoxLayout()
        preview_layout.addStretch()
        self.preview_addresses_btn = QPushButton("Preview on Map")
        self.preview_addresses_btn.clicked.connect(self.preview_addresses)
        preview_layout.addWidget(self.preview_addresses_btn)
        layout.addLayout(preview_layout)
        
        layout.addStretch()
        tab.setLayout(layout)
        
        return tab
    
    def create_edit_tab(self):
        """Create manual editing tab"""
        tab = QWidget()
        layout = QVBoxLayout()
        
        # Instructions
        info_label = QLabel("Select a building on the map to edit its address")
        info_label.setWordWrap(True)
        layout.addWidget(info_label)
        
        # Search
        search_layout = QHBoxLayout()
        search_layout.addWidget(QLabel("Search:"))
        self.search_edit = QLineEdit()
        self.search_btn = QPushButton("Search")
        self.search_btn.clicked.connect(self.search_addresses)
        search_layout.addWidget(self.search_edit, 1)
        search_layout.addWidget(self.search_btn)
        layout.addLayout(search_layout)
        
        # Address list/table
        self.address_table = QTableWidget()
        self.address_table.setColumnCount(5)
        self.address_table.setHorizontalHeaderLabels(["ID", "House #", "Street", "Postal", "Full Address"])
        self.address_table.itemSelectionChanged.connect(self.on_address_selected)
        layout.addWidget(self.address_table)
        
        # Edit form
        edit_group = QGroupBox("Edit Selected Address")
        edit_layout = QVBoxLayout()
        
        house_layout = QHBoxLayout()
        house_layout.addWidget(QLabel("House Number:"))
        self.edit_house_number = QLineEdit()
        house_layout.addWidget(self.edit_house_number)
        edit_layout.addLayout(house_layout)
        
        street_layout = QHBoxLayout()
        street_layout.addWidget(QLabel("Street Name:"))
        self.edit_street_name = QLineEdit()
        street_layout.addWidget(self.edit_street_name)
        edit_layout.addLayout(street_layout)
        
        postal_layout = QHBoxLayout()
        postal_layout.addWidget(QLabel("Postal Code:"))
        self.edit_postal_code = QLineEdit()
        postal_layout.addWidget(self.edit_postal_code)
        edit_layout.addLayout(postal_layout)
        
        city_layout = QHBoxLayout()
        city_layout.addWidget(QLabel("City:"))
        self.edit_city = QLineEdit()
        city_layout.addWidget(self.edit_city)
        edit_layout.addLayout(city_layout)
        
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        self.save_edit_btn = QPushButton("Save Changes")
        self.save_edit_btn.clicked.connect(self.save_address_edit)
        button_layout.addWidget(self.save_edit_btn)
        edit_layout.addLayout(button_layout)
        
        edit_group.setLayout(edit_layout)
        layout.addWidget(edit_group)
        
        tab.setLayout(layout)
        
        return tab
    
    def create_database_tab(self):
        """Create database and export tab"""
        tab = QWidget()
        layout = QVBoxLayout()
        
        # Database statistics
        stats_group = QGroupBox("Database Statistics")
        stats_layout = QVBoxLayout()
        
        self.stats_text = QTextEdit()
        self.stats_text.setReadOnly(True)
        self.stats_text.setMaximumHeight(150)
        stats_layout.addWidget(self.stats_text)
        
        refresh_stats_btn = QPushButton("Refresh Statistics")
        refresh_stats_btn.clicked.connect(self.refresh_statistics)
        stats_layout.addWidget(refresh_stats_btn)
        
        stats_group.setLayout(stats_layout)
        layout.addWidget(stats_group)
        
        # Save to database
        save_group = QGroupBox("Save to Database")
        save_layout = QVBoxLayout()
        
        save_layout.addWidget(QLabel("Save the current work to the database:"))
        
        save_btn_layout = QHBoxLayout()
        self.save_all_btn = QPushButton("Save All Data")
        self.save_all_btn.clicked.connect(self.save_all_to_database)
        save_btn_layout.addWidget(self.save_all_btn)
        save_layout.addLayout(save_btn_layout)
        
        save_group.setLayout(save_layout)
        layout.addWidget(save_group)
        
        # Export
        export_group = QGroupBox("Export")
        export_layout = QVBoxLayout()
        
        export_layout.addWidget(QLabel("Export addresses to external formats:"))
        
        export_buttons_layout = QHBoxLayout()
        self.export_geojson_btn = QPushButton("Export GeoJSON")
        self.export_geojson_btn.clicked.connect(self.export_geojson)
        export_buttons_layout.addWidget(self.export_geojson_btn)
        
        self.export_csv_btn = QPushButton("Export CSV")
        self.export_csv_btn.clicked.connect(self.export_csv)
        export_buttons_layout.addWidget(self.export_csv_btn)
        
        export_layout.addLayout(export_buttons_layout)
        
        export_group.setLayout(export_layout)
        layout.addWidget(export_group)
        
        # External Database Export
        external_db_group = QGroupBox("Export to External Database")
        external_db_layout = QVBoxLayout()
        
        external_db_layout.addWidget(QLabel("Send addresses directly to an existing database (local or remote):"))
        
        # Database type selection
        db_type_layout = QHBoxLayout()
        db_type_layout.addWidget(QLabel("Database Type:"))
        self.db_type_combo = QComboBox()
        self.db_type_combo.addItems([
            "PostgreSQL",
            "MySQL/MariaDB",
            "Microsoft SQL Server",
            "Oracle Database",
            "SQLite (Remote)"
        ])
        db_type_layout.addWidget(self.db_type_combo)
        db_type_layout.addStretch()
        external_db_layout.addLayout(db_type_layout)
        
        # Connection details in a grid
        from qgis.PyQt.QtWidgets import QGridLayout
        conn_grid = QGridLayout()
        
        # Host
        conn_grid.addWidget(QLabel("Host/Server:"), 0, 0)
        self.db_host_edit = QLineEdit()
        self.db_host_edit.setPlaceholderText("localhost or IP address")
        conn_grid.addWidget(self.db_host_edit, 0, 1)
        
        # Port
        conn_grid.addWidget(QLabel("Port:"), 0, 2)
        self.db_port_edit = QLineEdit()
        self.db_port_edit.setPlaceholderText("Default port")
        self.db_port_edit.setMaximumWidth(80)
        conn_grid.addWidget(self.db_port_edit, 0, 3)
        
        # Database name
        conn_grid.addWidget(QLabel("Database:"), 1, 0)
        self.db_name_edit = QLineEdit()
        self.db_name_edit.setPlaceholderText("Database name")
        conn_grid.addWidget(self.db_name_edit, 1, 1)
        
        # Schema (optional)
        conn_grid.addWidget(QLabel("Schema:"), 1, 2)
        self.db_schema_edit = QLineEdit()
        self.db_schema_edit.setPlaceholderText("Optional")
        self.db_schema_edit.setMaximumWidth(80)
        conn_grid.addWidget(self.db_schema_edit, 1, 3)
        
        # Username
        conn_grid.addWidget(QLabel("Username:"), 2, 0)
        self.db_username_edit = QLineEdit()
        self.db_username_edit.setPlaceholderText("Database username")
        conn_grid.addWidget(self.db_username_edit, 2, 1)
        
        # Password
        conn_grid.addWidget(QLabel("Password:"), 2, 2)
        self.db_password_edit = QLineEdit()
        self.db_password_edit.setEchoMode(QLineEdit.Password)
        self.db_password_edit.setPlaceholderText("Password")
        self.db_password_edit.setMaximumWidth(150)
        conn_grid.addWidget(self.db_password_edit, 2, 3)
        
        # Table name
        conn_grid.addWidget(QLabel("Table Name:"), 3, 0)
        self.db_table_edit = QLineEdit()
        self.db_table_edit.setText("addresses")
        self.db_table_edit.setPlaceholderText("Target table")
        conn_grid.addWidget(self.db_table_edit, 3, 1)
        
        # Export mode
        conn_grid.addWidget(QLabel("Mode:"), 3, 2)
        self.db_export_mode_combo = QComboBox()
        self.db_export_mode_combo.addItems(["Append", "Replace", "Fail if exists"])
        self.db_export_mode_combo.setMaximumWidth(150)
        conn_grid.addWidget(self.db_export_mode_combo, 3, 3)
        
        external_db_layout.addLayout(conn_grid)
        
        # Connection buttons
        conn_buttons_layout = QHBoxLayout()
        
        self.test_db_connection_btn = QPushButton("Test Connection")
        self.test_db_connection_btn.clicked.connect(self.test_external_db_connection)
        conn_buttons_layout.addWidget(self.test_db_connection_btn)
        
        self.connect_external_db_btn = QPushButton("Connect")
        self.connect_external_db_btn.clicked.connect(self.connect_external_database)
        conn_buttons_layout.addWidget(self.connect_external_db_btn)
        
        self.disconnect_external_db_btn = QPushButton("Disconnect")
        self.disconnect_external_db_btn.clicked.connect(self.disconnect_external_database)
        self.disconnect_external_db_btn.setEnabled(False)
        conn_buttons_layout.addWidget(self.disconnect_external_db_btn)
        
        conn_buttons_layout.addStretch()
        external_db_layout.addLayout(conn_buttons_layout)
        
        # Connection status
        self.external_db_status_label = QLabel("Not connected")
        self.external_db_status_label.setStyleSheet("color: gray;")
        external_db_layout.addWidget(self.external_db_status_label)
        
        # Export options
        export_options_layout = QHBoxLayout()
        
        self.create_table_checkbox = QCheckBox("Create table if not exists")
        self.create_table_checkbox.setChecked(True)
        export_options_layout.addWidget(self.create_table_checkbox)
        
        export_options_layout.addStretch()
        external_db_layout.addLayout(export_options_layout)
        
        # Export button
        export_external_layout = QHBoxLayout()
        export_external_layout.addStretch()
        self.export_to_external_btn = QPushButton("Export Addresses to Database")
        self.export_to_external_btn.clicked.connect(self.export_to_external_database)
        self.export_to_external_btn.setEnabled(False)
        export_external_layout.addWidget(self.export_to_external_btn)
        external_db_layout.addLayout(export_external_layout)
        
        # Connection profiles
        profile_layout = QHBoxLayout()
        profile_layout.addWidget(QLabel("Quick Connect:"))
        self.db_profile_combo = QComboBox()
        self.db_profile_combo.addItem("-- Saved Profiles --")
        self.refresh_db_profiles()
        self.db_profile_combo.currentIndexChanged.connect(self.load_db_profile)
        profile_layout.addWidget(self.db_profile_combo, 1)
        
        self.save_profile_btn = QPushButton("Save Profile")
        self.save_profile_btn.clicked.connect(self.save_db_profile)
        profile_layout.addWidget(self.save_profile_btn)
        
        external_db_layout.addLayout(profile_layout)
        
        external_db_group.setLayout(external_db_layout)
        layout.addWidget(external_db_group)
        
        # Audit log
        audit_group = QGroupBox("Audit Log (Recent Changes)")
        audit_layout = QVBoxLayout()
        
        self.audit_log_text = QTextEdit()
        self.audit_log_text.setReadOnly(True)
        audit_layout.addWidget(self.audit_log_text)
        
        refresh_audit_btn = QPushButton("Refresh Audit Log")
        refresh_audit_btn.clicked.connect(self.refresh_audit_log)
        audit_layout.addWidget(refresh_audit_btn)
        
        audit_group.setLayout(audit_layout)
        layout.addWidget(audit_group)
        
        layout.addStretch()
        tab.setLayout(layout)
        
        return tab
    
    # Event handlers
    def refresh_layers(self):
        """Refresh layer combo boxes"""
        self.buildings_combo.clear()
        self.roads_combo.clear()
        self.postal_combo.clear()
        self.postal_combo.addItem("None")
        
        layers = QgsProject.instance().mapLayers().values()
        
        for layer in layers:
            if isinstance(layer, QgsVectorLayer):
                geom_type = layer.geometryType()
                
                # Buildings (polygons)
                if geom_type == QgsWkbTypes.PolygonGeometry:
                    self.buildings_combo.addItem(layer.name(), layer.id())
                    self.postal_combo.addItem(layer.name(), layer.id())
                
                # Roads (lines)
                if geom_type == QgsWkbTypes.LineGeometry:
                    self.roads_combo.addItem(layer.name(), layer.id())
    
    def browse_dem(self):
        """Browse for DEM file"""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select DEM Raster",
            "",
            "Raster Files (*.tif *.tiff *.img);;All Files (*.*)"
        )
        
        if file_path:
            self.dem_path_edit.setText(file_path)
    
    def load_data(self):
        """Load selected layers"""
        try:
            # Get buildings layer
            buildings_id = self.buildings_combo.currentData()
            if not buildings_id:
                QMessageBox.warning(self, "Warning", "Please select a buildings layer")
                return
            
            self.buildings_layer = QgsProject.instance().mapLayer(buildings_id)
            
            # Get roads layer
            roads_id = self.roads_combo.currentData()
            if not roads_id:
                QMessageBox.warning(self, "Warning", "Please select a roads layer")
                return
            
            self.roads_layer = QgsProject.instance().mapLayer(roads_id)
            
            # Optional: postal zones
            postal_id = self.postal_combo.currentData()
            if postal_id:
                self.postal_zones_layer = QgsProject.instance().mapLayer(postal_id)
            
            # Optional: DEM
            dem_path = self.dem_path_edit.text()
            if dem_path and os.path.exists(dem_path):
                self.dem_path = dem_path
            
            self.status_label.setText(f"✓ Loaded: {self.buildings_layer.featureCount()} buildings, "
                                     f"{self.roads_layer.featureCount()} roads")
            
            QMessageBox.information(self, "Success", "Data loaded successfully!")
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load data: {str(e)}")
    
    def run_topology_correction(self):
        """Run topology correction on roads"""
        if not self.roads_layer:
            QMessageBox.warning(self, "Warning", "Please load data first")
            return
        
        try:
            self.status_label.setText("Correcting topology...")
            self.progress_bar.setVisible(True)
            self.progress_bar.setRange(0, 0)  # Indeterminate
            
            # Convert to GeoDataFrame
            roads_gdf = self.layer_utils.layer_to_geodataframe(self.roads_layer)
            
            # Run correction
            corrector = TopologyCorrector(
                snap_tolerance=self.snap_tolerance_spin.value(),
                angle_tolerance=self.angle_tolerance_spin.value()
            )
            
            self.corrected_roads_gdf, quality_score, corrections_log = corrector.correct_road_network(roads_gdf)
            
            # Display results
            results = f"Topology Correction Complete!\n\n"
            results += f"Quality Score: {quality_score:.2f}%\n\n"
            results += "Corrections Applied:\n"
            for log_entry in corrections_log:
                results += f"  • {log_entry}\n"
            
            self.topology_results_text.setText(results)
            
            # Store quality score
            self.corrected_roads_gdf['topology_corrected'] = True
            self.corrected_roads_gdf['quality_score'] = quality_score
            
            self.status_label.setText("✓ Topology correction complete")
            self.progress_bar.setVisible(False)
            
            QMessageBox.information(self, "Success", f"Topology corrected! Quality score: {quality_score:.2f}%")
            
        except Exception as e:
            self.progress_bar.setVisible(False)
            self.status_label.setText("Error during topology correction")
            QMessageBox.critical(self, "Error", f"Topology correction failed: {str(e)}")
            QgsMessageLog.logMessage(str(e), 'Urban Address Manager', Qgis.Critical)
    
    def run_address_assignment(self):
        """Run address assignment"""
        if not self.buildings_layer or not self.roads_layer:
            QMessageBox.warning(self, "Warning", "Please load data first")
            return
        
        try:
            self.status_label.setText("Assigning addresses...")
            self.progress_bar.setVisible(True)
            self.progress_bar.setRange(0, 0)
            
            # Convert layers to GeoDataFrames
            buildings_gdf = self.layer_utils.layer_to_geodataframe(self.buildings_layer)
            
            # Use corrected roads if available, otherwise original
            if self.corrected_roads_gdf is not None:
                roads_gdf = self.corrected_roads_gdf
            else:
                roads_gdf = self.layer_utils.layer_to_geodataframe(self.roads_layer)
            
            # Optional postal zones
            postal_zones_gdf = None
            if self.postal_zones_layer:
                postal_zones_gdf = self.layer_utils.layer_to_geodataframe(self.postal_zones_layer)
            
            # Configure and run address assignment
            config = {
                'max_building_road_distance': self.max_distance_spin.value()
            }
            
            assigner = AddressAssigner(config)
            
            self.addressed_buildings_gdf, quality_stats = assigner.assign_addresses(
                buildings_gdf,
                roads_gdf,
                postal_zones_gdf,
                self.dem_path
            )
            
            # Display results
            results = f"Address Assignment Complete!\n\n"
            results += f"Total Buildings: {quality_stats['total']}\n"
            results += f"Addressed: {quality_stats['addressed']}\n"
            results += f"Unaddressed: {quality_stats['unaddressed']}\n"
            results += f"Too Far from Road: {quality_stats['too_far']}\n"
            results += f"Duplicate Addresses: {quality_stats['duplicates']}\n"
            results += f"Coverage: {quality_stats['coverage_percent']:.1f}%\n"
            
            self.address_results_text.setText(results)
            
            self.status_label.setText("✓ Address assignment complete")
            self.progress_bar.setVisible(False)
            
            QMessageBox.information(self, "Success", 
                                  f"Addresses assigned! Coverage: {quality_stats['coverage_percent']:.1f}%")
            
        except Exception as e:
            self.progress_bar.setVisible(False)
            self.status_label.setText("Error during address assignment")
            QMessageBox.critical(self, "Error", f"Address assignment failed: {str(e)}")
            QgsMessageLog.logMessage(str(e), 'Urban Address Manager', Qgis.Critical)
    
    def preview_addresses(self):
        """Preview addresses on map"""
        if self.addressed_buildings_gdf is None:
            QMessageBox.warning(self, "Warning", "Please run address assignment first")
            return
        
        try:
            # Create a temporary layer
            layer = self.layer_utils.geodataframe_to_layer(
                self.addressed_buildings_gdf,
                "Addressed Buildings",
                self.buildings_layer.crs()
            )
            
            # Style the layer
            self.layer_utils.style_address_layer(layer)
            
            # Add to map
            QgsProject.instance().addMapLayer(layer)
            
            self.status_label.setText("✓ Addresses previewed on map")
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to preview: {str(e)}")
    
    def search_addresses(self):
        """Search addresses"""
        search_term = self.search_edit.text()
        
        if not search_term:
            # Load all if empty
            self.load_address_table()
            return
        
        try:
            addresses = self.db_manager.search_addresses(search_term)
            self.populate_address_table(addresses)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Search failed: {str(e)}")
    
    def load_address_table(self):
        """Load all addresses into table"""
        try:
            addresses = self.db_manager.get_all_addresses()
            self.populate_address_table(addresses)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load addresses: {str(e)}")
    
    def populate_address_table(self, addresses):
        """Populate address table with data"""
        self.address_table.setRowCount(0)
        
        for address in addresses[:100]:  # Limit to 100 for performance
            row = self.address_table.rowCount()
            self.address_table.insertRow(row)
            
            self.address_table.setItem(row, 0, QTableWidgetItem(str(address.id)))
            self.address_table.setItem(row, 1, QTableWidgetItem(str(address.house_number or '')))
            self.address_table.setItem(row, 2, QTableWidgetItem(address.street_name or ''))
            self.address_table.setItem(row, 3, QTableWidgetItem(address.postal_code or ''))
            self.address_table.setItem(row, 4, QTableWidgetItem(address.full_address or ''))
    
    def on_address_selected(self):
        """Handle address selection in table"""
        selected_items = self.address_table.selectedItems()
        
        if not selected_items:
            return
        
        row = selected_items[0].row()
        address_id = int(self.address_table.item(row, 0).text())
        
        # Load address details
        address = self.db_manager.get_address_by_building_id(address_id)
        
        if address:
            self.edit_house_number.setText(str(address.house_number or ''))
            self.edit_street_name.setText(address.street_name or '')
            self.edit_postal_code.setText(address.postal_code or '')
            self.edit_city.setText(address.city or '')
    
    def save_address_edit(self):
        """Save manual address edit"""
        selected_items = self.address_table.selectedItems()
        
        if not selected_items:
            QMessageBox.warning(self, "Warning", "Please select an address first")
            return
        
        row = selected_items[0].row()
        address_id = int(self.address_table.item(row, 0).text())
        
        try:
            updates = {
                'house_number': int(self.edit_house_number.text()) if self.edit_house_number.text() else None,
                'street_name': self.edit_street_name.text(),
                'postal_code': self.edit_postal_code.text(),
                'city': self.edit_city.text()
            }
            
            self.db_manager.update_address_manually(address_id, updates, user='manual_edit')
            
            QMessageBox.information(self, "Success", "Address updated successfully!")
            self.load_address_table()
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to update address: {str(e)}")
    
    def save_all_to_database(self):
        """Save all data to database"""
        try:
            self.status_label.setText("Saving to database...")
            self.progress_bar.setVisible(True)
            self.progress_bar.setRange(0, 0)
            
            # Save roads
            if self.corrected_roads_gdf is not None:
                self.db_manager.save_roads(self.corrected_roads_gdf)
            
            # Save buildings and addresses
            if self.addressed_buildings_gdf is not None:
                self.db_manager.save_buildings(self.addressed_buildings_gdf)
                self.db_manager.save_addresses(self.addressed_buildings_gdf)
            
            self.progress_bar.setVisible(False)
            self.status_label.setText("✓ Saved to database")
            
            QMessageBox.information(self, "Success", "All data saved to database!")
            self.refresh_statistics()
            
        except Exception as e:
            self.progress_bar.setVisible(False)
            QMessageBox.critical(self, "Error", f"Failed to save: {str(e)}")
    
    def refresh_statistics(self):
        """Refresh database statistics"""
        try:
            stats = self.db_manager.get_statistics()
            
            stats_text = f"""Database Statistics:
            
Total Buildings: {stats['total_buildings']}
Total Roads: {stats['total_roads']}
Total Addresses: {stats['total_addresses']}
Validated Addresses: {stats['validated_addresses']}
Manually Edited: {stats['manually_edited']}
Conflicts: {stats['conflicts']}
Too Far from Road: {stats['too_far']}
"""
            
            self.stats_text.setText(stats_text)
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load statistics: {str(e)}")
    
    def refresh_audit_log(self):
        """Refresh audit log"""
        try:
            logs = self.db_manager.get_audit_log(limit=50)
            
            log_text = "Recent Changes:\n\n"
            
            for log in logs:
                log_text += f"[{log.timestamp}] {log.action.upper()}: {log.entity_type} #{log.entity_id}\n"
                if log.field_name:
                    log_text += f"  {log.field_name}: {log.old_value} → {log.new_value}\n"
                if log.comment:
                    log_text += f"  Note: {log.comment}\n"
                log_text += "\n"
            
            self.audit_log_text.setText(log_text)
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load audit log: {str(e)}")
    
    def export_geojson(self):
        """Export addresses to GeoJSON"""
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export GeoJSON",
            "",
            "GeoJSON Files (*.geojson *.json);;All Files (*.*)"
        )
        
        if file_path:
            try:
                self.db_manager.export_to_geojson(file_path)
                QMessageBox.information(self, "Success", f"Exported to {file_path}")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Export failed: {str(e)}")
    
    def export_csv(self):
        """Export addresses to CSV"""
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export CSV",
            "",
            "CSV Files (*.csv);;All Files (*.*)"
        )
        
        if file_path:
            try:
                if self.addressed_buildings_gdf is not None:
                    # Export from current work
                    df = self.addressed_buildings_gdf.drop(columns=['geometry', 'entrance_point'])
                    df.to_csv(file_path, index=False)
                    QMessageBox.information(self, "Success", f"Exported to {file_path}")
                else:
                    QMessageBox.warning(self, "Warning", "No addresses to export")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Export failed: {str(e)}")
    
    def test_external_db_connection(self):
        """Test connection to external database"""
        try:
            # Get connection details
            db_type_map = {
                'PostgreSQL': 'postgresql',
                'MySQL/MariaDB': 'mysql',
                'Microsoft SQL Server': 'mssql',
                'Oracle Database': 'oracle',
                'SQLite (Remote)': 'sqlite'
            }
            
            db_type = db_type_map.get(self.db_type_combo.currentText())
            host = self.db_host_edit.text()
            port = self.db_port_edit.text() or None
            database = self.db_name_edit.text()
            username = self.db_username_edit.text()
            password = self.db_password_edit.text()
            schema = self.db_schema_edit.text() or None
            
            # Validate inputs
            if not database:
                QMessageBox.warning(self, "Warning", "Please enter database name")
                return
            
            if db_type != 'sqlite' and not username:
                QMessageBox.warning(self, "Warning", "Please enter username")
                return
            
            # Build connection string
            conn_str = self.external_db.build_connection_string(
                db_type, host, port, database, username, password,
                schema=schema
            )
            
            # Test connection
            self.status_label.setText("Testing database connection...")
            success, message = self.external_db.test_connection(conn_str, db_type)
            
            if success:
                QMessageBox.information(self, "Success", message)
                self.status_label.setText("✓ Connection test successful")
            else:
                QMessageBox.critical(self, "Connection Failed", message)
                self.status_label.setText("✗ Connection test failed")
        
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Connection test error: {str(e)}")
    
    def connect_external_database(self):
        """Connect to external database"""
        try:
            # Get connection details
            db_type_map = {
                'PostgreSQL': 'postgresql',
                'MySQL/MariaDB': 'mysql',
                'Microsoft SQL Server': 'mssql',
                'Oracle Database': 'oracle',
                'SQLite (Remote)': 'sqlite'
            }
            
            db_type = db_type_map.get(self.db_type_combo.currentText())
            host = self.db_host_edit.text()
            port = self.db_port_edit.text() or None
            database = self.db_name_edit.text()
            username = self.db_username_edit.text()
            password = self.db_password_edit.text()
            schema = self.db_schema_edit.text() or None
            
            # Validate inputs
            if not database:
                QMessageBox.warning(self, "Warning", "Please enter database name")
                return
            
            # Build connection string
            conn_str = self.external_db.build_connection_string(
                db_type, host, port, database, username, password,
                schema=schema
            )
            
            # Connect
            self.status_label.setText("Connecting to external database...")
            success = self.external_db.connect(conn_str, db_type)
            
            if success:
                self.external_db_connected = True
                self.external_db_status_label.setText(f"✓ Connected to {self.db_type_combo.currentText()}")
                self.external_db_status_label.setStyleSheet("color: green; font-weight: bold;")
                self.export_to_external_btn.setEnabled(True)
                self.connect_external_db_btn.setEnabled(False)
                self.disconnect_external_db_btn.setEnabled(True)
                self.status_label.setText("✓ Connected to external database")
                
                QMessageBox.information(self, "Success", 
                                      f"Connected to {self.db_type_combo.currentText()} database!")
            else:
                QMessageBox.critical(self, "Connection Failed", 
                                   "Failed to connect. Check credentials and try again.")
        
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Connection error: {str(e)}")
    
    def disconnect_external_database(self):
        """Disconnect from external database"""
        self.external_db.disconnect()
        self.external_db_connected = False
        self.external_db_status_label.setText("Not connected")
        self.external_db_status_label.setStyleSheet("color: gray;")
        self.export_to_external_btn.setEnabled(False)
        self.connect_external_db_btn.setEnabled(True)
        self.disconnect_external_db_btn.setEnabled(False)
        self.status_label.setText("Disconnected from external database")
    
    def export_to_external_database(self):
        """Export addresses to external database"""
        if not self.external_db_connected:
            QMessageBox.warning(self, "Warning", "Please connect to database first")
            return
        
        if self.addressed_buildings_gdf is None:
            QMessageBox.warning(self, "Warning", "No addresses to export. Please run address assignment first.")
            return
        
        try:
            table_name = self.db_table_edit.text() or 'addresses'
            schema = self.db_schema_edit.text() or None
            
            # Get export mode
            mode_map = {
                'Append': 'append',
                'Replace': 'replace',
                'Fail if exists': 'fail'
            }
            mode = mode_map.get(self.db_export_mode_combo.currentText(), 'append')
            
            # Check if table exists and create if needed
            if self.create_table_checkbox.isChecked():
                table_exists = self.external_db.table_exists(table_name, schema)
                
                if not table_exists:
                    self.status_label.setText("Creating table in external database...")
                    created = self.external_db.create_address_table(table_name, schema)
                    
                    if not created:
                        QMessageBox.critical(self, "Error", "Failed to create table")
                        return
            
            # Confirm export
            count = len(self.addressed_buildings_gdf[self.addressed_buildings_gdf['full_address'].notna()])
            
            reply = QMessageBox.question(
                self,
                "Confirm Export",
                f"Export {count} addresses to external database?\n\n"
                f"Table: {schema + '.' if schema else ''}{table_name}\n"
                f"Mode: {mode}",
                QMessageBox.Yes | QMessageBox.No
            )
            
            if reply == QMessageBox.No:
                return
            
            # Export
            self.status_label.setText("Exporting addresses to external database...")
            self.progress_bar.setVisible(True)
            self.progress_bar.setRange(0, 0)
            
            success, exported_count, message = self.external_db.export_addresses(
                self.addressed_buildings_gdf,
                table_name,
                schema,
                mode
            )
            
            self.progress_bar.setVisible(False)
            
            if success:
                self.status_label.setText(f"✓ Exported {exported_count} addresses to external database")
                QMessageBox.information(self, "Success", message)
            else:
                self.status_label.setText("✗ Export failed")
                QMessageBox.critical(self, "Export Failed", message)
        
        except Exception as e:
            self.progress_bar.setVisible(False)
            QMessageBox.critical(self, "Error", f"Export error: {str(e)}")
    
    def save_db_profile(self):
        """Save current database connection as a profile"""
        from qgis.PyQt.QtWidgets import QInputDialog
        
        profile_name, ok = QInputDialog.getText(
            self,
            "Save Connection Profile",
            "Profile name:"
        )
        
        if ok and profile_name:
            connection_info = {
                'db_type': self.db_type_combo.currentText(),
                'host': self.db_host_edit.text(),
                'port': self.db_port_edit.text(),
                'database': self.db_name_edit.text(),
                'username': self.db_username_edit.text(),
                'schema': self.db_schema_edit.text(),
                'table': self.db_table_edit.text()
            }
            
            success = self.external_db.save_connection_profile(profile_name, connection_info)
            
            if success:
                QMessageBox.information(self, "Success", f"Profile '{profile_name}' saved!")
                self.refresh_db_profiles()
            else:
                QMessageBox.warning(self, "Error", "Failed to save profile")
    
    def load_db_profile(self):
        """Load a saved database connection profile"""
        profile_name = self.db_profile_combo.currentText()
        
        if profile_name == "-- Saved Profiles --":
            return
        
        profile = self.external_db.load_connection_profile(profile_name)
        
        if profile:
            self.db_type_combo.setCurrentText(profile.get('db_type', 'PostgreSQL'))
            self.db_host_edit.setText(profile.get('host', ''))
            self.db_port_edit.setText(profile.get('port', ''))
            self.db_name_edit.setText(profile.get('database', ''))
            self.db_username_edit.setText(profile.get('username', ''))
            self.db_schema_edit.setText(profile.get('schema', ''))
            self.db_table_edit.setText(profile.get('table', 'addresses'))
            
            QMessageBox.information(self, "Profile Loaded", 
                                  f"Profile '{profile_name}' loaded. Please enter password and connect.")
    
    def refresh_db_profiles(self):
        """Refresh list of saved database profiles"""
        self.db_profile_combo.clear()
        self.db_profile_combo.addItem("-- Saved Profiles --")
        
        profiles = self.external_db.get_saved_profiles()
        for profile in profiles:
            self.db_profile_combo.addItem(profile)
    
    def closeEvent(self, event):
        """Handle dialog close"""
        # Disconnect from external database if connected
        if self.external_db_connected:
            self.external_db.disconnect()
        
        self.closingPlugin.emit()
        event.accept()
