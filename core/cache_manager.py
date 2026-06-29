"""
Intelligent caching system for Urban Address Manager
"""
import time
from datetime import datetime, timedelta
from collections import OrderedDict
from typing import Any, Optional, Callable


class Cache:
    """Generic LRU cache with TTL support"""
    
    def __init__(self, max_size=100, ttl_seconds=None):
        """
        Initialize cache
        
        Args:
            max_size: Maximum number of items to store
            ttl_seconds: Time to live for cache entries (None = no expiration)
        """
        self.max_size = max_size
        self.ttl_seconds = ttl_seconds
        self.cache = OrderedDict()
        self.timestamps = {}
    
    def put(self, key: str, value: Any):
        """Add or update cache entry"""
        if key in self.cache:
            self.cache.move_to_end(key)
        self.cache[key] = value
        self.timestamps[key] = time.time()
        
        # Evict oldest if over capacity
        if len(self.cache) > self.max_size:
            oldest_key = next(iter(self.cache))
            del self.cache[oldest_key]
            del self.timestamps[oldest_key]
    
    def get(self, key: str) -> Optional[Any]:
        """Retrieve cache entry"""
        if key not in self.cache:
            return None
        
        # Check TTL
        if self.ttl_seconds:
            age = time.time() - self.timestamps[key]
            if age > self.ttl_seconds:
                del self.cache[key]
                del self.timestamps[key]
                return None
        
        self.cache.move_to_end(key)
        return self.cache[key]
    
    def clear(self):
        """Clear entire cache"""
        self.cache.clear()
        self.timestamps.clear()
    
    def size(self):
        """Get current cache size"""
        return len(self.cache)
    
    def get_stats(self):
        """Get cache statistics"""
        return {
            'size': len(self.cache),
            'max_size': self.max_size,
            'keys': list(self.cache.keys())
        }


class SpatialIndexCache:
    """Cache for spatial indices (KDTree, etc.)"""
    
    def __init__(self):
        self.kdtrees = {}
        self.spatial_indices = {}
        self.timestamps = {}
    
    def set_kdtree(self, name: str, kdtree, geometry_hash: str):
        """Cache a KDTree"""
        self.kdtrees[name] = {
            'tree': kdtree,
            'hash': geometry_hash,
            'timestamp': time.time()
        }
    
    def get_kdtree(self, name: str, geometry_hash: str):
        """Retrieve KDTree if hash matches (geometry unchanged)"""
        if name not in self.kdtrees:
            return None
        
        cached = self.kdtrees[name]
        if cached['hash'] == geometry_hash:
            return cached['tree']
        
        # Hash mismatch - invalidate
        del self.kdtrees[name]
        return None
    
    def set_spatial_index(self, name: str, index, data_hash: str):
        """Cache a spatial index"""
        self.spatial_indices[name] = {
            'index': index,
            'hash': data_hash,
            'timestamp': time.time()
        }
    
    def get_spatial_index(self, name: str, data_hash: str):
        """Retrieve spatial index if hash matches"""
        if name not in self.spatial_indices:
            return None
        
        cached = self.spatial_indices[name]
        if cached['hash'] == data_hash:
            return cached['index']
        
        del self.spatial_indices[name]
        return None
    
    def clear(self):
        """Clear all spatial indices"""
        self.kdtrees.clear()
        self.spatial_indices.clear()


class DEMCache:
    """Cache for Digital Elevation Model data"""
    
    def __init__(self, max_files=3):
        self.dem_data = {}
        self.dem_transforms = {}
        self.dem_paths = {}
        self.max_files = max_files
    
    def set_dem(self, path: str, dem_array, transform):
        """Cache DEM data"""
        # Evict oldest if over limit
        if len(self.dem_data) >= self.max_files:
            oldest = next(iter(self.dem_data))
            del self.dem_data[oldest]
            del self.dem_transforms[oldest]
        
        self.dem_data[path] = dem_array
        self.dem_transforms[path] = transform
    
    def get_dem(self, path: str):
        """Retrieve cached DEM"""
        if path in self.dem_data:
            return self.dem_data[path], self.dem_transforms[path]
        return None, None
    
    def clear(self, path: str = None):
        """Clear DEM cache"""
        if path:
            if path in self.dem_data:
                del self.dem_data[path]
            if path in self.dem_transforms:
                del self.dem_transforms[path]
        else:
            self.dem_data.clear()
            self.dem_transforms.clear()


class GraphCache:
    """Cache for road network graphs"""
    
    def __init__(self):
        self.graphs = {}
        self.data_hashes = {}
    
    def set_graph(self, name: str, graph, data_hash: str):
        """Cache a network graph"""
        self.graphs[name] = graph
        self.data_hashes[name] = data_hash
    
    def get_graph(self, name: str, data_hash: str):
        """Retrieve graph if data hash matches"""
        if name in self.graphs:
            if self.data_hashes[name] == data_hash:
                return self.graphs[name]
            else:
                # Data changed - invalidate
                del self.graphs[name]
                del self.data_hashes[name]
        return None
    
    def clear(self):
        """Clear graph cache"""
        self.graphs.clear()
        self.data_hashes.clear()


class CacheManager:
    """Central cache management system"""
    
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        
        self._initialized = True
        self.general_cache = Cache(max_size=500, ttl_seconds=3600)
        self.spatial_cache = SpatialIndexCache()
        self.dem_cache = DEMCache()
        self.graph_cache = GraphCache()
    
    def get_cached(self, key: str, compute_fn: Callable, *args, **kwargs):
        """Get cached value or compute if not cached"""
        value = self.general_cache.get(key)
        if value is not None:
            return value
        
        # Compute and cache
        value = compute_fn(*args, **kwargs)
        self.general_cache.put(key, value)
        return value
    
    def invalidate(self, pattern: str = None):
        """Invalidate cache entries"""
        if pattern:
            if '*' in pattern:
                # Wildcard pattern matching
                prefix = pattern.replace('*', '')
                keys_to_remove = [k for k in self.general_cache.cache.keys() if k.startswith(prefix)]
                for k in keys_to_remove:
                    del self.general_cache.cache[k]
                    if k in self.general_cache.timestamps:
                        del self.general_cache.timestamps[k]
            else:
                # Exact match
                if pattern in self.general_cache.cache:
                    del self.general_cache.cache[pattern]
                    if pattern in self.general_cache.timestamps:
                        del self.general_cache.timestamps[pattern]
        else:
            # Clear all caches
            self.clear_all()
    
    def clear_all(self):
        """Clear all caches"""
        self.general_cache.clear()
        self.spatial_cache.clear()
        self.dem_cache.clear()
        self.graph_cache.clear()
    
    def get_stats(self):
        """Get cache statistics"""
        return {
            'general': self.general_cache.get_stats(),
            'spatial_kdtrees': len(self.spatial_cache.kdtrees),
            'spatial_indices': len(self.spatial_cache.spatial_indices),
            'dem_files': len(self.dem_cache.dem_data),
            'graphs': len(self.graph_cache.graphs)
        }


# Singleton instance
_cache_manager = CacheManager()


def get_cache_manager():
    """Get the cache manager instance"""
    return _cache_manager
