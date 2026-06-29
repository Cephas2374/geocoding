"""
Layer utility functions for QGIS
"""
import geopandas as gpd
from qgis.core import (QgsVectorLayer, QgsFeature, QgsGeometry, QgsField,
                       QgsProject, QgsSymbol, QgsRendererCategory,
                       QgsCategorizedSymbolRenderer, QgsMarkerSymbol,
                       QgsFillSymbol, QgsLineSymbol)
from qgis.PyQt.QtCore import QVariant
from qgis.PyQt.QtGui import QColor
from shapely.geometry import mapping, shape
from shapely import wkt
import json


class LayerUtils:
    """Utilities for working with QGIS layers"""
    
    def __init__(self, iface):
        """Initialize with QGIS interface"""
        self.iface = iface
    
    def layer_to_geodataframe(self, layer):
        """Convert QGIS vector layer to GeoDataFrame"""
        features = []
        
        for feature in layer.getFeatures():
            # Get geometry
            geom = feature.geometry()
            geom_wkt = geom.asWkt()
            shapely_geom = wkt.loads(geom_wkt)
            
            # Get attributes
            attrs = feature.attributesMap() if hasattr(feature, 'attributesMap') else {}
            if not attrs:
                # Alternative method
                attrs = {field.name(): feature[field.name()] for field in layer.fields()}
            
            # Combine
            feature_dict = attrs.copy()
            feature_dict['geometry'] = shapely_geom
            features.append(feature_dict)
        
        # Create GeoDataFrame
        if features:
            gdf = gpd.GeoDataFrame(features, crs=layer.crs().toWkt())
        else:
            gdf = gpd.GeoDataFrame(columns=['geometry'], crs=layer.crs().toWkt())
        
        return gdf
    
    def geodataframe_to_layer(self, gdf, layer_name, crs):
        """Convert GeoDataFrame to QGIS vector layer"""
        # Determine geometry type
        if gdf.empty:
            return None
        
        geom_type = gdf.geometry.geom_type.iloc[0]
        
        if 'Polygon' in geom_type:
            geom_type_str = 'Polygon'
        elif 'Line' in geom_type:
            geom_type_str = 'LineString'
        else:
            geom_type_str = 'Point'
        
        # Create memory layer
        crs_str = crs.authid() if hasattr(crs, 'authid') else 'EPSG:4326'
        layer = QgsVectorLayer(f"{geom_type_str}?crs={crs_str}", layer_name, "memory")
        
        provider = layer.dataProvider()
        
        # Add fields
        fields = []
        for col in gdf.columns:
            if col != 'geometry':
                # Determine field type
                dtype = gdf[col].dtype
                
                if dtype == 'int64':
                    fields.append(QgsField(col, QVariant.Int))
                elif dtype == 'float64':
                    fields.append(QgsField(col, QVariant.Double))
                elif dtype == 'bool':
                    fields.append(QgsField(col, QVariant.Bool))
                else:
                    fields.append(QgsField(col, QVariant.String))
        
        provider.addAttributes(fields)
        layer.updateFields()
        
        # Add features
        features = []
        for idx, row in gdf.iterrows():
            feature = QgsFeature()
            
            # Set geometry
            geom_wkt = row.geometry.wkt
            qgs_geom = QgsGeometry.fromWkt(geom_wkt)
            feature.setGeometry(qgs_geom)
            
            # Set attributes
            attrs = []
            for col in gdf.columns:
                if col != 'geometry':
                    value = row[col]
                    # Handle None/NaN
                    if value is None or (isinstance(value, float) and pd.isna(value)):
                        attrs.append(None)
                    else:
                        attrs.append(value)
            
            feature.setAttributes(attrs)
            features.append(feature)
        
        provider.addFeatures(features)
        layer.updateExtents()
        
        return layer
    
    def style_address_layer(self, layer):
        """Apply styling to address layer"""
        # Create categories based on validation status
        categories = []
        
        # Addressed and validated (green)
        symbol1 = QgsFillSymbol.createSimple({
            'color': '0,255,0,80',
            'outline_color': '0,150,0,255',
            'outline_width': '0.5'
        })
        category1 = QgsRendererCategory('True', symbol1, 'Validated')
        categories.append(category1)
        
        # Addressed but not validated (yellow)
        symbol2 = QgsFillSymbol.createSimple({
            'color': '255,255,0,80',
            'outline_color': '200,200,0,255',
            'outline_width': '0.5'
        })
        category2 = QgsRendererCategory('False', symbol2, 'Not Validated')
        categories.append(category2)
        
        # Create renderer
        renderer = QgsCategorizedSymbolRenderer('validated', categories)
        layer.setRenderer(renderer)
        layer.triggerRepaint()
    
    def style_road_layer(self, layer, quality_field='quality_score'):
        """Apply styling to road layer based on topology quality"""
        # Create symbol for roads
        symbol = QgsLineSymbol.createSimple({
            'color': '50,50,200,255',
            'width': '1.0'
        })
        
        layer.renderer().setSymbol(symbol)
        layer.triggerRepaint()
    
    def add_labels_to_layer(self, layer, field_name):
        """Add labels to layer"""
        from qgis.core import QgsPalLayerSettings, QgsTextFormat, QgsVectorLayerSimpleLabeling
        
        # Create label settings
        label_settings = QgsPalLayerSettings()
        label_settings.fieldName = field_name
        label_settings.enabled = True
        
        # Text format
        text_format = QgsTextFormat()
        text_format.setSize(10)
        text_format.setColor(QColor(0, 0, 0))
        label_settings.setFormat(text_format)
        
        # Apply to layer
        labeling = QgsVectorLayerSimpleLabeling(label_settings)
        layer.setLabeling(labeling)
        layer.setLabelsEnabled(True)
        layer.triggerRepaint()
    
    def highlight_feature(self, layer, feature_id):
        """Highlight a specific feature on the map"""
        from qgis.gui import QgsHighlight
        
        feature = layer.getFeature(feature_id)
        
        if feature:
            highlight = QgsHighlight(self.iface.mapCanvas(), feature.geometry(), layer)
            highlight.setColor(QColor(255, 0, 0, 128))
            highlight.setWidth(3)
            highlight.show()
            
            return highlight
        
        return None
    
    def zoom_to_feature(self, layer, feature_id):
        """Zoom map to specific feature"""
        feature = layer.getFeature(feature_id)
        
        if feature:
            bbox = feature.geometry().boundingBox()
            bbox.scale(1.5)  # Add some padding
            self.iface.mapCanvas().setExtent(bbox)
            self.iface.mapCanvas().refresh()
    
    def create_spatial_index(self, layer):
        """Create spatial index for layer"""
        from qgis.core import QgsSpatialIndex
        
        index = QgsSpatialIndex(layer.getFeatures())
        return index
    
    def get_features_within_distance(self, layer, point, distance):
        """Get features within distance of a point"""
        from qgis.core import QgsRectangle
        
        bbox = QgsRectangle(
            point.x() - distance,
            point.y() - distance,
            point.x() + distance,
            point.y() + distance
        )
        
        features = []
        for feature in layer.getFeatures():
            if feature.geometry().intersects(bbox):
                actual_distance = feature.geometry().distance(QgsGeometry.fromPointXY(point))
                if actual_distance <= distance:
                    features.append(feature)
        
        return features
