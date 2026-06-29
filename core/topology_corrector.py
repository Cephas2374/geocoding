"""
Topology correction module for road networks
"""
import networkx as nx
import geopandas as gpd
from shapely.geometry import LineString, Point, MultiLineString
from shapely.ops import linemerge, unary_union, snap
import numpy as np
from typing import List, Tuple, Dict
from qgis.core import QgsMessageLog, Qgis


class TopologyCorrector:
    """Corrects topology issues in road networks"""
    
    def __init__(self, snap_tolerance=0.0001, angle_tolerance=15):
        """
        Initialize topology corrector
        
        Args:
            snap_tolerance: Distance threshold for snapping (in layer units)
            angle_tolerance: Angle threshold for detecting pseudo-nodes (degrees)
        """
        self.snap_tolerance = snap_tolerance
        self.angle_tolerance = angle_tolerance
        self.corrections_log = []
    
    def correct_road_network(self, roads_gdf):
        """
        Main method to correct road network topology
        
        Args:
            roads_gdf: GeoDataFrame containing road geometries
            
        Returns:
            Corrected GeoDataFrame
        """
        self.corrections_log = []
        QgsMessageLog.logMessage("Starting topology correction...", 'Urban Address Manager', Qgis.Info)
        
        # Make a copy to preserve original
        corrected = roads_gdf.copy()
        
        # Step 1: Remove duplicate geometries
        corrected = self._remove_duplicates(corrected)
        
        # Step 2: Fix dangles and overshoots
        corrected = self._fix_dangles(corrected)
        
        # Step 3: Fix undershoots
        corrected = self._fix_undershoots(corrected)
        
        # Step 4: Split roads at intersections
        corrected = self._split_at_intersections(corrected)
        
        # Step 5: Remove pseudo-nodes
        corrected = self._remove_pseudo_nodes(corrected)
        
        # Step 6: Ensure proper connectivity
        corrected = self._ensure_connectivity(corrected)
        
        # Step 7: Validate topology
        quality_score = self._calculate_quality_score(corrected)
        
        QgsMessageLog.logMessage(
            f"Topology correction completed. Quality score: {quality_score:.2f}%",
            'Urban Address Manager',
            Qgis.Info
        )
        
        return corrected, quality_score, self.corrections_log
    
    def _remove_duplicates(self, gdf):
        """Remove duplicate road geometries"""
        initial_count = len(gdf)
        gdf = gdf.drop_duplicates(subset=['geometry'])
        removed = initial_count - len(gdf)
        
        if removed > 0:
            self.corrections_log.append(f"Removed {removed} duplicate roads")
            QgsMessageLog.logMessage(f"Removed {removed} duplicates", 'Urban Address Manager', Qgis.Info)
        
        return gdf
    
    def _fix_dangles(self, gdf):
        """Fix dangles (road endpoints not connected to network)"""
        fixed_count = 0
        geometries = []
        
        for idx, row in gdf.iterrows():
            geom = row.geometry
            if isinstance(geom, LineString):
                # Check if endpoints are near other roads
                start_point = Point(geom.coords[0])
                end_point = Point(geom.coords[-1])
                
                # Find nearby roads
                for idx2, row2 in gdf.iterrows():
                    if idx != idx2 and isinstance(row2.geometry, LineString):
                        # Snap endpoints if within tolerance
                        if start_point.distance(row2.geometry) < self.snap_tolerance:
                            nearest = row2.geometry.interpolate(row2.geometry.project(start_point))
                            coords = list(geom.coords)
                            coords[0] = (nearest.x, nearest.y)
                            geom = LineString(coords)
                            fixed_count += 1
                        
                        if end_point.distance(row2.geometry) < self.snap_tolerance:
                            nearest = row2.geometry.interpolate(row2.geometry.project(end_point))
                            coords = list(geom.coords)
                            coords[-1] = (nearest.x, nearest.y)
                            geom = LineString(coords)
                            fixed_count += 1
            
            geometries.append(geom)
        
        gdf['geometry'] = geometries
        
        if fixed_count > 0:
            self.corrections_log.append(f"Fixed {fixed_count} dangle endpoints")
            QgsMessageLog.logMessage(f"Fixed {fixed_count} dangles", 'Urban Address Manager', Qgis.Info)
        
        return gdf
    
    def _fix_undershoots(self, gdf):
        """Fix undershoots (roads that should connect but don't quite meet)"""
        fixed_count = 0
        geometries = list(gdf.geometry)
        
        for i in range(len(geometries)):
            if isinstance(geometries[i], LineString):
                for j in range(i + 1, len(geometries)):
                    if isinstance(geometries[j], LineString):
                        # Check if endpoints are close
                        for endpoint_i in [0, -1]:
                            for endpoint_j in [0, -1]:
                                pt_i = Point(geometries[i].coords[endpoint_i])
                                pt_j = Point(geometries[j].coords[endpoint_j])
                                
                                dist = pt_i.distance(pt_j)
                                if 0 < dist < self.snap_tolerance * 2:
                                    # Snap to midpoint
                                    mid_x = (pt_i.x + pt_j.x) / 2
                                    mid_y = (pt_i.y + pt_j.y) / 2
                                    
                                    coords_i = list(geometries[i].coords)
                                    coords_i[endpoint_i] = (mid_x, mid_y)
                                    geometries[i] = LineString(coords_i)
                                    
                                    coords_j = list(geometries[j].coords)
                                    coords_j[endpoint_j] = (mid_x, mid_y)
                                    geometries[j] = LineString(coords_j)
                                    
                                    fixed_count += 1
        
        gdf['geometry'] = geometries
        
        if fixed_count > 0:
            self.corrections_log.append(f"Fixed {fixed_count} undershoots")
            QgsMessageLog.logMessage(f"Fixed {fixed_count} undershoots", 'Urban Address Manager', Qgis.Info)
        
        return gdf
    
    def _split_at_intersections(self, gdf):
        """Split roads at intersection points"""
        # Build spatial index for efficiency
        from shapely.strtree import STRtree
        
        geometries = list(gdf.geometry)
        tree = STRtree(geometries)
        
        new_geometries = []
        new_attributes = []
        
        for idx, row in gdf.iterrows():
            geom = row.geometry
            if not isinstance(geom, LineString):
                new_geometries.append(geom)
                new_attributes.append(row.to_dict())
                continue
            
            # Find intersecting roads
            intersecting_indices = tree.query(geom)
            split_points = []
            
            for other_idx in intersecting_indices:
                if other_idx != idx:
                    other_geom = geometries[other_idx]
                    if isinstance(other_geom, LineString):
                        intersection = geom.intersection(other_geom)
                        if intersection.geom_type == 'Point':
                            # Don't split at endpoints
                            if not (intersection.equals(Point(geom.coords[0])) or 
                                   intersection.equals(Point(geom.coords[-1]))):
                                split_points.append(intersection)
            
            # Split geometry at intersection points
            if split_points:
                segments = self._split_line_at_points(geom, split_points)
                for segment in segments:
                    new_geometries.append(segment)
                    new_attributes.append(row.to_dict())
            else:
                new_geometries.append(geom)
                new_attributes.append(row.to_dict())
        
        # Create new GeoDataFrame
        result = gpd.GeoDataFrame(new_attributes, geometry=new_geometries, crs=gdf.crs)
        
        splits = len(result) - len(gdf)
        if splits > 0:
            self.corrections_log.append(f"Split roads at {splits} intersections")
            QgsMessageLog.logMessage(f"Split at {splits} intersections", 'Urban Address Manager', Qgis.Info)
        
        return result
    
    def _split_line_at_points(self, line, points):
        """Split a LineString at multiple points"""
        coords = list(line.coords)
        segments = []
        
        # Calculate distances along line for split points
        split_distances = []
        for point in points:
            dist = line.project(point)
            split_distances.append(dist)
        
        split_distances = sorted(set(split_distances))
        
        if not split_distances:
            return [line]
        
        # Create segments
        current_coords = [coords[0]]
        current_dist = 0
        split_idx = 0
        
        for i in range(1, len(coords)):
            segment_length = Point(coords[i-1]).distance(Point(coords[i]))
            
            while split_idx < len(split_distances) and split_distances[split_idx] <= current_dist + segment_length:
                # Interpolate split point
                ratio = (split_distances[split_idx] - current_dist) / segment_length
                split_x = coords[i-1][0] + ratio * (coords[i][0] - coords[i-1][0])
                split_y = coords[i-1][1] + ratio * (coords[i][1] - coords[i-1][1])
                
                current_coords.append((split_x, split_y))
                if len(current_coords) >= 2:
                    segments.append(LineString(current_coords))
                current_coords = [(split_x, split_y)]
                split_idx += 1
            
            current_coords.append(coords[i])
            current_dist += segment_length
        
        if len(current_coords) >= 2:
            segments.append(LineString(current_coords))
        
        return segments if segments else [line]
    
    def _remove_pseudo_nodes(self, gdf):
        """Remove pseudo-nodes (degree-2 nodes where roads continue straight)"""
        # Build network graph
        G = self._build_network_graph(gdf)
        
        # Find pseudo-nodes (degree 2 nodes with similar angles)
        pseudo_nodes = []
        for node in G.nodes():
            if G.degree(node) == 2:
                neighbors = list(G.neighbors(node))
                if len(neighbors) == 2:
                    # Calculate angle between edges
                    angle = self._calculate_angle_between_edges(node, neighbors[0], neighbors[1])
                    if abs(180 - angle) < self.angle_tolerance:
                        pseudo_nodes.append(node)
        
        if pseudo_nodes:
            self.corrections_log.append(f"Identified {len(pseudo_nodes)} pseudo-nodes")
            # Note: Actual merging would be implemented here
            QgsMessageLog.logMessage(f"Found {len(pseudo_nodes)} pseudo-nodes", 'Urban Address Manager', Qgis.Info)
        
        return gdf
    
    def _ensure_connectivity(self, gdf):
        """Ensure road network is properly connected"""
        G = self._build_network_graph(gdf)
        
        # Check for disconnected components
        num_components = nx.number_connected_components(G.to_undirected())
        
        if num_components > 1:
            self.corrections_log.append(f"Warning: Network has {num_components} disconnected components")
            QgsMessageLog.logMessage(
                f"Network has {num_components} disconnected components",
                'Urban Address Manager',
                Qgis.Warning
            )
        
        return gdf
    
    def _build_network_graph(self, gdf):
        """Build NetworkX graph from road GeoDataFrame"""
        G = nx.MultiDiGraph()
        
        for idx, row in gdf.iterrows():
            geom = row.geometry
            if isinstance(geom, LineString):
                coords = list(geom.coords)
                start = tuple(coords[0])
                end = tuple(coords[-1])
                
                G.add_edge(start, end, 
                          geometry=geom,
                          name=row.get('name', ''),
                          road_type=row.get('type', ''))
        
        return G
    
    def _calculate_angle_between_edges(self, node, neighbor1, neighbor2):
        """Calculate angle between two edges at a node"""
        # Simplified angle calculation
        v1 = np.array([neighbor1[0] - node[0], neighbor1[1] - node[1]])
        v2 = np.array([neighbor2[0] - node[0], neighbor2[1] - node[1]])
        
        cos_angle = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2))
        cos_angle = np.clip(cos_angle, -1, 1)
        angle = np.degrees(np.arccos(cos_angle))
        
        return angle
    
    def _calculate_quality_score(self, gdf):
        """Calculate topology quality score (0-100)"""
        G = self._build_network_graph(gdf)
        
        score = 100.0
        
        # Penalty for disconnected components
        num_components = nx.number_connected_components(G.to_undirected())
        if num_components > 1:
            score -= min(20, (num_components - 1) * 5)
        
        # Bonus for proper connectivity
        if len(G.nodes()) > 0:
            avg_degree = sum(dict(G.degree()).values()) / len(G.nodes())
            if avg_degree < 2:
                score -= 10
        
        return max(0, min(100, score))
