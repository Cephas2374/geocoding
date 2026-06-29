"""
Address assignment engine with DEM integration
"""
import geopandas as gpd
import numpy as np
import rasterio
from shapely.geometry import Point, LineString, Polygon
from shapely.ops import nearest_points
from scipy.spatial import cKDTree
from typing import Dict, List, Tuple, Optional
from qgis.core import QgsMessageLog, Qgis


class AddressAssigner:
    """Assigns addresses to buildings based on spatial analysis"""
    
    def __init__(self, config):
        """
        Initialize address assigner
        
        Args:
            config: Configuration object
        """
        self.config = config
        self.max_distance = config.get('max_building_road_distance', 100)  # meters
        self.dem_path = None
        self.dem_data = None
        self.dem_transform = None
        
    def assign_addresses(self, buildings_gdf, roads_gdf, postal_zones_gdf=None, dem_path=None):
        """
        Main method to assign addresses to buildings
        
        Args:
            buildings_gdf: GeoDataFrame containing building polygons
            roads_gdf: GeoDataFrame containing road geometries with names
            postal_zones_gdf: Optional GeoDataFrame with postal code boundaries
            dem_path: Optional path to Digital Elevation Model raster
            
        Returns:
            GeoDataFrame with address information added
        """
        QgsMessageLog.logMessage("Starting address assignment...", 'Urban Address Manager', Qgis.Info)
        
        # Load DEM if provided
        if dem_path:
            self._load_dem(dem_path)
        
        # Make a copy
        addressed_buildings = buildings_gdf.copy()
        
        # Step 1: Find nearest road for each building
        addressed_buildings = self._assign_nearest_roads(addressed_buildings, roads_gdf)
        
        # Step 2: Calculate building orientation and entrance point
        addressed_buildings = self._calculate_entrance_points(addressed_buildings, roads_gdf)
        
        # Step 3: Assign house numbers based on position along road
        addressed_buildings = self._assign_house_numbers(addressed_buildings, roads_gdf)
        
        # Step 4: Calculate floor information from DEM
        if self.dem_data is not None:
            addressed_buildings = self._calculate_floor_info(addressed_buildings)
        
        # Step 5: Assign postal codes
        if postal_zones_gdf is not None:
            addressed_buildings = self._assign_postal_codes(addressed_buildings, postal_zones_gdf)
        
        # Step 6: Build complete addresses
        addressed_buildings = self._build_full_addresses(addressed_buildings)
        
        # Step 7: Quality check
        quality_stats = self._quality_check(addressed_buildings)
        
        # Step 8: Extract coordinates (x, y, z)
        addressed_buildings = self._extract_coordinates(addressed_buildings)
        
        QgsMessageLog.logMessage(
            f"Address assignment completed. {quality_stats['addressed']} buildings addressed.",
            'Urban Address Manager',
            Qgis.Info
        )
        
        return addressed_buildings, quality_stats
    
    def _load_dem(self, dem_path):
        """Load Digital Elevation Model"""
        try:
            with rasterio.open(dem_path) as src:
                self.dem_data = src.read(1)
                self.dem_transform = src.transform
                self.dem_path = dem_path
                QgsMessageLog.logMessage("DEM loaded successfully", 'Urban Address Manager', Qgis.Info)
        except Exception as e:
            QgsMessageLog.logMessage(f"Error loading DEM: {str(e)}", 'Urban Address Manager', Qgis.Warning)
            self.dem_data = None
    
    def _assign_nearest_roads(self, buildings_gdf, roads_gdf):
        """Assign nearest road to each building"""
        # Build spatial index for roads
        from shapely.strtree import STRtree
        
        road_tree = STRtree(roads_gdf.geometry)
        
        nearest_road_ids = []
        nearest_road_names = []
        distances_to_road = []
        
        for idx, building in buildings_gdf.iterrows():
            building_centroid = building.geometry.centroid
            
            # Find nearest road
            nearest_geom = road_tree.nearest(building_centroid)
            nearest_idx = roads_gdf[roads_gdf.geometry == nearest_geom].index[0]
            
            distance = building_centroid.distance(nearest_geom)
            
            nearest_road_ids.append(nearest_idx)
            nearest_road_names.append(roads_gdf.loc[nearest_idx, 'name'] if 'name' in roads_gdf.columns else f'Road_{nearest_idx}')
            distances_to_road.append(distance)
        
        buildings_gdf['road_id'] = nearest_road_ids
        buildings_gdf['street_name'] = nearest_road_names
        buildings_gdf['road_distance'] = distances_to_road
        
        # Flag buildings too far from roads
        buildings_gdf['too_far'] = buildings_gdf['road_distance'] > self.max_distance
        
        return buildings_gdf
    
    def _calculate_entrance_points(self, buildings_gdf, roads_gdf):
        """Calculate likely entrance point for each building"""
        entrance_points = []
        
        for idx, building in buildings_gdf.iterrows():
            if building['too_far']:
                entrance_points.append(building.geometry.centroid)
                continue
            
            road_geom = roads_gdf.loc[building['road_id'], 'geometry']
            
            # Find the point on the building closest to the road
            if isinstance(building.geometry, Polygon):
                # Get building boundary
                boundary = building.geometry.boundary
                
                # Find closest point on boundary to road
                nearest_on_boundary, nearest_on_road = nearest_points(boundary, road_geom)
                entrance_points.append(nearest_on_boundary)
            else:
                entrance_points.append(building.geometry.centroid)
        
        buildings_gdf['entrance_point'] = entrance_points
        
        return buildings_gdf
    
    def _assign_house_numbers(self, buildings_gdf, roads_gdf):
        """Assign house numbers based on position along road"""
        house_numbers = []
        
        # Group buildings by road
        for road_id in buildings_gdf['road_id'].unique():
            road_buildings = buildings_gdf[buildings_gdf['road_id'] == road_id].copy()
            road_geom = roads_gdf.loc[road_id, 'geometry']
            
            # Calculate position along road for each building
            positions = []
            for idx, building in road_buildings.iterrows():
                entrance = building['entrance_point']
                # Project entrance point onto road
                position = road_geom.project(entrance)
                positions.append((idx, position))
            
            # Sort by position
            positions.sort(key=lambda x: x[1])
            
            # Determine which side of road each building is on
            sides = []
            for idx, pos in positions:
                entrance = road_buildings.loc[idx, 'entrance_point']
                side = self._determine_road_side(entrance, road_geom, pos)
                sides.append(side)
            
            # Assign numbers (odd on left, even on right)
            left_counter = 1
            right_counter = 2
            
            for (idx, pos), side in zip(positions, sides):
                if side == 'left':
                    house_numbers.append((idx, left_counter))
                    left_counter += 2
                else:
                    house_numbers.append((idx, right_counter))
                    right_counter += 2
        
        # Apply house numbers
        number_dict = dict(house_numbers)
        buildings_gdf['house_number'] = buildings_gdf.index.map(lambda x: number_dict.get(x, 0))
        
        return buildings_gdf
    
    def _determine_road_side(self, point, road, position_along_road):
        """Determine which side of the road a point is on"""
        # Get a small segment of the road at the projection point
        try:
            # Get point on road at position
            point_on_road = road.interpolate(position_along_road)
            
            # Get direction vector of road
            offset = 0.0001  # small offset
            if position_along_road + offset <= road.length:
                next_point = road.interpolate(position_along_road + offset)
            else:
                next_point = road.interpolate(road.length)
            
            # Calculate cross product to determine side
            dx = next_point.x - point_on_road.x
            dy = next_point.y - point_on_road.y
            
            px = point.x - point_on_road.x
            py = point.y - point_on_road.y
            
            cross = dx * py - dy * px
            
            return 'left' if cross > 0 else 'right'
        except:
            return 'right'
    
    def _calculate_floor_info(self, buildings_gdf):
        """Calculate floor information using DEM"""
        elevations = []
        estimated_floors = []
        
        for idx, building in buildings_gdf.iterrows():
            try:
                # Sample elevation at building centroid
                centroid = building.geometry.centroid
                row, col = rasterio.transform.rowcol(self.dem_transform, centroid.x, centroid.y)
                
                if 0 <= row < self.dem_data.shape[0] and 0 <= col < self.dem_data.shape[1]:
                    elevation = float(self.dem_data[row, col])
                    elevations.append(elevation)
                    
                    # Estimate floors (assume 3m per floor, ground level at elevation)
                    # If building has height attribute, use it
                    if 'height' in building and building['height'] and building['height'] > 0:
                        floors = max(1, int(building['height'] / 3))
                    else:
                        # Default assumption
                        floors = 1
                    
                    estimated_floors.append(floors)
                else:
                    elevations.append(None)
                    estimated_floors.append(1)
            except:
                elevations.append(None)
                estimated_floors.append(1)
        
        buildings_gdf['elevation'] = elevations
        buildings_gdf['floors'] = estimated_floors
        
        # Calculate slope for basement detection
        slopes = []
        for idx, building in buildings_gdf.iterrows():
            if building['elevation'] is not None and isinstance(building.geometry, Polygon):
                # Sample elevations at corners
                coords = list(building.geometry.exterior.coords)
                corner_elevations = []
                
                for coord in coords[:4]:  # Sample first 4 corners
                    try:
                        row, col = rasterio.transform.rowcol(self.dem_transform, coord[0], coord[1])
                        if 0 <= row < self.dem_data.shape[0] and 0 <= col < self.dem_data.shape[1]:
                            corner_elevations.append(float(self.dem_data[row, col]))
                    except:
                        pass
                
                if len(corner_elevations) > 1:
                    slope = np.std(corner_elevations)
                    slopes.append(slope)
                else:
                    slopes.append(0)
            else:
                slopes.append(0)
        
        buildings_gdf['terrain_slope'] = slopes
        
        # Flag potential basements (slope > threshold)
        buildings_gdf['has_basement'] = buildings_gdf['terrain_slope'] > 2.0
        
        return buildings_gdf
    
    def _assign_postal_codes(self, buildings_gdf, postal_zones_gdf):
        """Assign postal codes based on spatial join"""
        # Spatial join with postal zones
        joined = gpd.sjoin(buildings_gdf, postal_zones_gdf, how='left', predicate='within')
        
        # Extract postal code
        if 'postal_code' in postal_zones_gdf.columns:
            buildings_gdf['postal_code'] = joined['postal_code']
        elif 'postcode' in postal_zones_gdf.columns:
            buildings_gdf['postal_code'] = joined['postcode']
        else:
            buildings_gdf['postal_code'] = None
        
        return buildings_gdf
    
    def _build_full_addresses(self, buildings_gdf):
        """Build complete address strings"""
        full_addresses = []
        
        for idx, building in buildings_gdf.iterrows():
            if building['too_far'] or building['house_number'] == 0:
                full_addresses.append(None)
                continue
            
            address_parts = []
            
            # House number
            if 'house_number' in building and building['house_number']:
                address_parts.append(str(int(building['house_number'])))
            
            # Street name
            if 'street_name' in building and building['street_name']:
                address_parts.append(building['street_name'])
            
            # Postal code
            if 'postal_code' in building and building['postal_code']:
                address_parts.append(str(building['postal_code']))
            
            # City (if available)
            if 'city' in building and building['city']:
                address_parts.append(building['city'])
            
            full_address = ', '.join(address_parts) if address_parts else None
            full_addresses.append(full_address)
        
        buildings_gdf['full_address'] = full_addresses
        
        return buildings_gdf
    
    def _quality_check(self, buildings_gdf):
        """Perform quality check on assigned addresses"""
        total = len(buildings_gdf)
        addressed = buildings_gdf['full_address'].notna().sum()
        too_far = buildings_gdf['too_far'].sum()
        duplicates = buildings_gdf['full_address'].duplicated().sum()
        
        stats = {
            'total': total,
            'addressed': addressed,
            'unaddressed': total - addressed,
            'too_far': too_far,
            'duplicates': duplicates,
            'coverage_percent': (addressed / total * 100) if total > 0 else 0
        }
        
        if duplicates > 0:
            QgsMessageLog.logMessage(
                f"Warning: {duplicates} duplicate addresses found",
                'Urban Address Manager',
                Qgis.Warning
            )
        
        return stats    
    def _extract_coordinates(self, buildings_gdf):
        """Extract x, y, z coordinates from geometry and elevation"""
        x_coords = []
        y_coords = []
        z_coords = []
        
        for idx, building in buildings_gdf.iterrows():
            # Get centroid coordinates
            centroid = building.geometry.centroid
            x_coords.append(centroid.x)
            y_coords.append(centroid.y)
            
            # Get elevation (z) - use elevation column if available, else 0
            z = building.get('elevation', 0)
            if z is None:
                z = 0
            z_coords.append(float(z))
        
        buildings_gdf['x'] = x_coords
        buildings_gdf['y'] = y_coords
        buildings_gdf['z'] = z_coords
        
        return buildings_gdf