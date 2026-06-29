"""
Urban Address Manager QGIS Plugin
"""

def classFactory(iface):
    """Load UrbanAddressManager class from file urban_address_manager."""
    from .urban_address_manager import UrbanAddressManager
    return UrbanAddressManager(iface)
