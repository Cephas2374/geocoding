"""
Main plugin class for Urban Address Manager
"""
import os
from qgis.PyQt.QtCore import QSettings, QTranslator, QCoreApplication, Qt
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QAction, QMessageBox
from qgis.core import QgsProject, QgsMessageLog, Qgis

from .gui.main_dialog import UrbanAddressManagerDialog
from .core.database_manager import DatabaseManager
from .core.config import Config


class UrbanAddressManager:
    """QGIS Plugin Implementation."""

    def __init__(self, iface):
        """Constructor."""
        self.iface = iface
        self.plugin_dir = os.path.dirname(__file__)
        
        # Initialize plugin directory
        if not os.path.exists(os.path.join(self.plugin_dir, 'data')):
            os.makedirs(os.path.join(self.plugin_dir, 'data'))
        
        # Initialize config
        self.config = Config()
        
        # Initialize database
        self.db_manager = DatabaseManager(self.config.get_db_path())
        
        # Declare instance attributes
        self.actions = []
        self.menu = '&Urban Address Manager'
        self.toolbar = self.iface.addToolBar('UrbanAddressManager')
        self.toolbar.setObjectName('UrbanAddressManager')
        
        self.pluginIsActive = False
        self.dlg = None

    def add_action(self, icon_path, text, callback, enabled_flag=True,
                   add_to_menu=True, add_to_toolbar=True, status_tip=None,
                   whats_this=None, parent=None):
        """Add a toolbar icon to the toolbar."""
        icon = QIcon(icon_path)
        action = QAction(icon, text, parent)
        action.triggered.connect(callback)
        action.setEnabled(enabled_flag)

        if status_tip is not None:
            action.setStatusTip(status_tip)

        if whats_this is not None:
            action.setWhatsThis(whats_this)

        if add_to_toolbar:
            self.toolbar.addAction(action)

        if add_to_menu:
            self.iface.addPluginToVectorMenu(self.menu, action)

        self.actions.append(action)
        return action

    def initGui(self):
        """Create the menu entries and toolbar icons inside the QGIS GUI."""
        icon_path = os.path.join(self.plugin_dir, 'icon.png')
        self.add_action(
            icon_path,
            text='Urban Address Manager',
            callback=self.run,
            parent=self.iface.mainWindow())

    def onClosePlugin(self):
        """Cleanup necessary items here when plugin dialog is closed."""
        self.pluginIsActive = False

    def unload(self):
        """Removes the plugin menu item and icon from QGIS GUI."""
        for action in self.actions:
            self.iface.removePluginVectorMenu('&Urban Address Manager', action)
            self.iface.removeToolBarIcon(action)
        del self.toolbar

    def run(self):
        """Run method that loads and starts the plugin."""
        if not self.pluginIsActive:
            self.pluginIsActive = True

            # Create the dialog with elements (after translation) and keep reference
            if self.dlg is None:
                self.dlg = UrbanAddressManagerDialog(
                    self.iface,
                    self.db_manager,
                    self.config
                )
                self.dlg.closingPlugin.connect(self.onClosePlugin)

            # Show the dialog
            self.dlg.show()
            # Run the dialog event loop
            self.dlg.exec_()
