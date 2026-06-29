"""
Geometry utility functions
"""
from shapely.geometry import Point, LineString, Polygon, MultiPolygon
from shapely.ops import transform, nearest_points
import math


def calculate_building_orientation(polygon):
    """
    Calculate the orientation of a building polygon
    
    Returns:
        Angle in degrees (0-360)
    """
    if isinstance(polygon, MultiPolygon):
        polygon = max(polygon.geoms, key=lambda p: p.area)
    
    # Get minimum rotated rectangle
    min_rect = polygon.minimum_rotated_rectangle
    
    # Get coordinates
    coords = list(min_rect.exterior.coords)
    
    # Calculate angle of longest side
    max_length = 0
    angle = 0
    
    for i in range(len(coords) - 1):
        p1 = coords[i]
        p2 = coords[i + 1]
        
        length = math.sqrt((p2[0] - p1[0])**2 + (p2[1] - p1[1])**2)
        
        if length > max_length:
            max_length = length
            angle = math.atan2(p2[1] - p1[1], p2[0] - p1[0])
    
    # Convert to degrees
    angle_degrees = math.degrees(angle)
    
    # Normalize to 0-360
    if angle_degrees < 0:
        angle_degrees += 360
    
    return angle_degrees


def get_building_frontage(polygon, road_line):
    """
    Get the side of a building facing a road
    
    Returns:
        LineString representing the frontage
    """
    if isinstance(polygon, MultiPolygon):
        polygon = max(polygon.geoms, key=lambda p: p.area)
    
    boundary = polygon.boundary
    
    # Find the closest point on building to road
    closest_on_building, closest_on_road = nearest_points(boundary, road_line)
    
    # Get a small buffer around the closest point
    buffer_dist = polygon.length * 0.1
    buffer = closest_on_building.buffer(buffer_dist)
    
    # Find the building edge intersecting this buffer
    intersection = boundary.intersection(buffer)
    
    if intersection.geom_type == 'LineString':
        return intersection
    elif intersection.geom_type == 'MultiLineString':
        # Return the longest segment
        return max(intersection.geoms, key=lambda line: line.length)
    else:
        # Fallback: return the boundary segment nearest to road
        return boundary


def interpolate_elevation_along_line(line, dem_array, dem_transform, num_points=10):
    """
    Sample elevation values along a line
    
    Returns:
        List of elevation values
    """
    import rasterio.transform
    
    elevations = []
    
    for i in range(num_points):
        fraction = i / (num_points - 1)
        point = line.interpolate(fraction, normalized=True)
        
        try:
            row, col = rasterio.transform.rowcol(dem_transform, point.x, point.y)
            
            if 0 <= row < dem_array.shape[0] and 0 <= col < dem_array.shape[1]:
                elevation = float(dem_array[row, col])
                elevations.append(elevation)
        except:
            pass
    
    return elevations


def calculate_perpendicular_distance(point, line):
    """
    Calculate perpendicular distance from point to line
    
    Returns:
        Distance in map units
    """
    return point.distance(line)


def extend_line(line, distance, direction='both'):
    """
    Extend a line by a given distance
    
    Args:
        line: LineString to extend
        distance: Distance to extend
        direction: 'start', 'end', or 'both'
    
    Returns:
        Extended LineString
    """
    coords = list(line.coords)
    
    if direction in ['start', 'both']:
        # Extend at start
        p1, p2 = coords[0], coords[1]
        dx = p1[0] - p2[0]
        dy = p1[1] - p2[1]
        length = math.sqrt(dx**2 + dy**2)
        
        if length > 0:
            dx /= length
            dy /= length
            new_start = (p1[0] + dx * distance, p1[1] + dy * distance)
            coords = [new_start] + coords
    
    if direction in ['end', 'both']:
        # Extend at end
        p1, p2 = coords[-2], coords[-1]
        dx = p2[0] - p1[0]
        dy = p2[1] - p1[1]
        length = math.sqrt(dx**2 + dy**2)
        
        if length > 0:
            dx /= length
            dy /= length
            new_end = (p2[0] + dx * distance, p2[1] + dy * distance)
            coords = coords + [new_end]
    
    return LineString(coords)


def simplify_geometry(geometry, tolerance):
    """
    Simplify geometry while preserving topology
    
    Returns:
        Simplified geometry
    """
    return geometry.simplify(tolerance, preserve_topology=True)


def buffer_to_minimum_area(polygon, min_area):
    """
    Buffer a polygon until it reaches a minimum area
    
    Returns:
        Buffered polygon
    """
    if polygon.area >= min_area:
        return polygon
    
    # Calculate required buffer distance
    # Approximate: π * r² = area, so r = sqrt(area / π)
    current_radius = math.sqrt(polygon.area / math.pi)
    required_radius = math.sqrt(min_area / math.pi)
    buffer_distance = required_radius - current_radius
    
    return polygon.buffer(buffer_distance)
