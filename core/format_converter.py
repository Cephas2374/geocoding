"""
Extended import/export format support
"""
import os
from typing import Optional, Dict, List, Any
import geopandas as gpd
import pandas as pd
from shapely.geometry import mapping
import json
from .logger import get_logger


class FormatConverter:
    """Convert between different geospatial formats"""
    
    SUPPORTED_FORMATS = {
        'geojson': 'GeoJSON',
        'shapefile': 'Shapefile',
        'geopackage': 'GeoPackage',
        'csv': 'CSV',
        'excel': 'Excel',
        'gml': 'GML (Geography Markup Language)',
        'kml': 'KML (Keyhole Markup Language)',
        'wfs': 'WFS (Web Feature Service)'
    }
    
    def __init__(self):
        self.logger = get_logger()
    
    def detect_format(self, filepath: str) -> str:
        """Auto-detect file format from extension"""
        _, ext = os.path.splitext(filepath.lower())
        
        format_map = {
            '.geojson': 'geojson',
            '.json': 'geojson',
            '.shp': 'shapefile',
            '.gpkg': 'geopackage',
            '.csv': 'csv',
            '.xls': 'excel',
            '.xlsx': 'excel',
            '.gml': 'gml',
            '.kml': 'kml'
        }
        
        return format_map.get(ext, 'unknown')
    
    def import_geodata(self, filepath: str, layer_name: str = None, 
                       crs: str = None) -> gpd.GeoDataFrame:
        """
        Import geodata from various formats
        
        Args:
            filepath: Path to file
            layer_name: Layer name (for formats with multiple layers)
            crs: Target CRS (EPSG code or string)
        
        Returns:
            GeoDataFrame
        """
        fmt = self.detect_format(filepath)
        
        self.logger.info(f"Importing {fmt} file: {filepath}")
        
        try:
            if fmt == 'geojson':
                gdf = gpd.read_file(filepath)
            
            elif fmt == 'shapefile':
                gdf = gpd.read_file(filepath)
            
            elif fmt == 'geopackage':
                if layer_name is None:
                    # List available layers
                    layers = gpd.io.file.fiona.listlayers(filepath)
                    layer_name = layers[0]
                    self.logger.info(f"Using layer: {layer_name}")
                gdf = gpd.read_file(filepath, layer=layer_name)
            
            elif fmt == 'gml':
                gdf = gpd.read_file(filepath)
            
            elif fmt == 'kml':
                # KML support via ogr2ogr or direct read
                try:
                    gdf = gpd.read_file(filepath)
                except Exception:
                    self.logger.warning("KML import using alternative method")
                    # Alternative: use fiona with driver specification
                    import fiona
                    with fiona.open(filepath, driver='KML') as src:
                        gdf = gpd.GeoDataFrame.from_features(src)
            
            elif fmt == 'csv':
                # CSV should have geometry column
                df = gpd.read_file(filepath)  # Try as GIS CSV first
                if 'geometry' not in df.columns:
                    # Try as regular CSV with x/y columns
                    df_csv = pd.read_csv(filepath)
                    if 'x' in df_csv.columns and 'y' in df_csv.columns:
                        geometry = gpd.points_from_xy(df_csv['x'], df_csv['y'])
                        gdf = gpd.GeoDataFrame(df_csv, geometry=geometry)
                    else:
                        raise ValueError("CSV must have 'x', 'y' columns or geometry column")
                else:
                    gdf = df
            
            elif fmt == 'excel':
                # Excel with geometry WKT
                import pandas as pd
                df = pd.read_excel(filepath)
                if 'geometry' in df.columns:
                    from shapely import wkt
                    geometry = df['geometry'].apply(wkt.loads)
                    gdf = gpd.GeoDataFrame(df, geometry=geometry)
                else:
                    raise ValueError("Excel file must have 'geometry' column with WKT")
            
            else:
                raise ValueError(f"Unsupported format: {fmt}")
            
            # Apply CRS if specified
            if crs:
                gdf = gdf.to_crs(crs)
            
            self.logger.info(f"Imported {len(gdf)} features from {fmt}")
            return gdf
        
        except Exception as e:
            self.logger.error(f"Error importing {fmt}: {str(e)}", exception=e)
            raise
    
    def export_geodata(self, gdf: gpd.GeoDataFrame, filepath: str, 
                       format: str = None, **kwargs) -> str:
        """
        Export GeoDataFrame to various formats
        
        Args:
            gdf: GeoDataFrame to export
            filepath: Output file path
            format: Export format (auto-detected if None)
            **kwargs: Format-specific options
        
        Returns:
            Path to exported file
        """
        if format is None:
            format = self.detect_format(filepath)
        
        self.logger.info(f"Exporting to {format}: {filepath}")
        
        try:
            if format == 'geojson' or format == 'json':
                gdf.to_file(filepath, driver='GeoJSON')
            
            elif format == 'shapefile':
                gdf.to_file(filepath, driver='ESRI Shapefile')
            
            elif format == 'geopackage':
                layer_name = kwargs.get('layer_name', 'addresses')
                gdf.to_file(filepath, driver='GPKG', layer=layer_name)
            
            elif format == 'gml':
                gdf.to_file(filepath, driver='GML')
            
            elif format == 'kml':
                gdf.to_file(filepath, driver='KML')
            
            elif format == 'csv':
                # Export with WKT geometry
                gdf['geometry'] = gdf['geometry'].apply(lambda x: x.wkt)
                gdf.to_csv(filepath, index=False)
            
            elif format == 'excel':
                # Export with WKT geometry
                gdf['geometry'] = gdf['geometry'].apply(lambda x: x.wkt)
                gdf.to_excel(filepath, index=False)
            
            else:
                raise ValueError(f"Unsupported export format: {format}")
            
            self.logger.info(f"Exported {len(gdf)} features to {format}")
            return filepath
        
        except Exception as e:
            self.logger.error(f"Error exporting to {format}: {str(e)}", exception=e)
            raise


class WFSConnector:
    """Connect to WFS (Web Feature Service) sources"""
    
    def __init__(self):
        self.logger = get_logger()
    
    def list_features(self, wfs_url: str) -> List[str]:
        """List available feature types from WFS"""
        try:
            import requests
            from xml.etree import ElementTree as ET
            
            # Get capabilities
            params = {
                'service': 'WFS',
                'version': '2.0.0',
                'request': 'GetCapabilities'
            }
            
            response = requests.get(wfs_url, params=params, timeout=10)
            response.raise_for_status()
            
            # Parse XML
            root = ET.fromstring(response.content)
            
            # Extract feature types
            features = []
            for ft in root.findall('.//{http://www.opengis.net/wfs/2.0.0}FeatureType'):
                name = ft.find('{http://www.opengis.net/wfs/2.0.0}Name')
                if name is not None:
                    features.append(name.text)
            
            return features
        
        except Exception as e:
            self.logger.error(f"Error listing WFS features: {str(e)}")
            return []
    
    def fetch_features(self, wfs_url: str, feature_type: str, 
                      crs: str = 'EPSG:4326', limit: int = 1000) -> gpd.GeoDataFrame:
        """Fetch features from WFS"""
        try:
            self.logger.info(f"Fetching {feature_type} from {wfs_url}")
            
            # Construct GetFeature request
            params = {
                'service': 'WFS',
                'version': '2.0.0',
                'request': 'GetFeature',
                'typeNames': feature_type,
                'outputFormat': 'application/json',
                'srsName': crs,
                'count': limit
            }
            
            import requests
            response = requests.get(wfs_url, params=params, timeout=30)
            response.raise_for_status()
            
            # Parse GeoJSON response
            gdf = gpd.read_file(response.text)
            
            self.logger.info(f"Fetched {len(gdf)} features")
            return gdf
        
        except Exception as e:
            self.logger.error(f"Error fetching WFS features: {str(e)}", exception=e)
            raise


class KMLExporter:
    """Enhanced KML export with styling"""
    
    def __init__(self):
        self.logger = get_logger()
    
    def export_with_style(self, gdf: gpd.GeoDataFrame, filepath: str,
                         style_field: str = None, color_map: Dict = None):
        """Export GeoDataFrame to KML with optional styling"""
        try:
            self.logger.info(f"Exporting to styled KML: {filepath}")
            
            # Simple KML export with color coding
            if style_field and color_map:
                # Create styled GeoJSON
                features = []
                for idx, row in gdf.iterrows():
                    feature = {
                        "type": "Feature",
                        "properties": row.drop('geometry').to_dict(),
                        "geometry": mapping(row.geometry)
                    }
                    
                    # Add style based on field value
                    if row[style_field] in color_map:
                        feature['properties']['_color'] = color_map[row[style_field]]
                    
                    features.append(feature)
                
                # Convert via intermediate GeoJSON
                temp_geojson = filepath.replace('.kml', '_temp.geojson')
                with open(temp_geojson, 'w') as f:
                    json.dump({"type": "FeatureCollection", "features": features}, f)
                
                gdf_temp = gpd.read_file(temp_geojson)
                gdf_temp.to_file(filepath, driver='KML')
                
                os.remove(temp_geojson)
            else:
                # Basic KML export
                gdf.to_file(filepath, driver='KML')
            
            self.logger.info(f"KML export complete")
            return filepath
        
        except Exception as e:
            self.logger.error(f"Error exporting KML: {str(e)}", exception=e)
            raise


# Singleton instances
_format_converter = FormatConverter()
_wfs_connector = WFSConnector()
_kml_exporter = KMLExporter()


def get_format_converter() -> FormatConverter:
    """Get format converter instance"""
    return _format_converter


def get_wfs_connector() -> WFSConnector:
    """Get WFS connector instance"""
    return _wfs_connector


def get_kml_exporter() -> KMLExporter:
    """Get KML exporter instance"""
    return _kml_exporter
