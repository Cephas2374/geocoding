"""
Database manager for Urban Address Manager - Enhanced with transaction support
"""
from sqlalchemy import create_engine, and_, or_, event
from sqlalchemy.orm import sessionmaker, scoped_session
from sqlalchemy.pool import StaticPool
from sqlalchemy.exc import SQLAlchemyError
from .models import Base, Building, Road, Address, AuditLog, PostalZone, Configuration
from .logger import get_logger
from shapely import wkt
from shapely.geometry import mapping
import json
from datetime import datetime
from contextlib import contextmanager
from qgis.core import QgsMessageLog, Qgis


class DatabaseManager:
    """Manages database operations with transaction support"""
    
    def __init__(self, db_path='urban_addresses.db'):
        """
        Initialize database manager
        
        Args:
            db_path: Path to SQLite database file
        """
        self.logger = get_logger()
        self.db_path = db_path
        
        # Create engine
        self.engine = create_engine(
            f'sqlite:///{db_path}',
            connect_args={'check_same_thread': False},
            poolclass=StaticPool
        )
        
        # Create tables
        Base.metadata.create_all(self.engine)
        
        # Create session factory
        session_factory = sessionmaker(bind=self.engine)
        self.Session = scoped_session(session_factory)
        
        self.logger.info(f"Database initialized: {db_path}")
    
    @contextmanager
    def transaction(self, session=None):
        """
        Context manager for transactions with automatic rollback on error
        
        Usage:
            with db_manager.transaction() as session:
                # Do work
        """
        if session is None:
            session = self.get_session()
            close_session = True
        else:
            close_session = False
        
        try:
            yield session
            session.commit()
            self.logger.debug("Transaction committed")
        except SQLAlchemyError as e:
            session.rollback()
            self.logger.error(f"Transaction rollback: {str(e)}", exception=e)
            raise
        except Exception as e:
            session.rollback()
            self.logger.error(f"Transaction failed: {str(e)}", exception=e)
            raise
        finally:
            if close_session:
                session.close()
    
    def get_session(self):
        """Get a new database session"""
        return self.Session()
    
    # Building operations
    def save_buildings(self, buildings_gdf, user='system'):
        """Save or update buildings from GeoDataFrame with transaction support"""
        saved_count = 0
        
        with self.transaction() as session:
            for idx, row in buildings_gdf.iterrows():
                # Check if building exists
                building = session.query(Building).filter_by(id=idx).first()
                
                if building is None:
                    # Create new building
                    building = Building(
                        id=idx,
                        geometry_wkt=row.geometry.wkt,
                        centroid_x=row.geometry.centroid.x,
                        centroid_y=row.geometry.centroid.y,
                        height=row.get('height'),
                        floors=row.get('floors', 1),
                        elevation=row.get('elevation'),
                        terrain_slope=row.get('terrain_slope'),
                        has_basement=row.get('has_basement', False),
                        building_type=row.get('type')
                    )
                    session.add(building)
                    action = 'create'
                else:
                    # Update existing
                    building.geometry_wkt = row.geometry.wkt
                    building.centroid_x = row.geometry.centroid.x
                    building.centroid_y = row.geometry.centroid.y
                    building.height = row.get('height')
                    building.floors = row.get('floors', 1)
                    building.elevation = row.get('elevation')
                    building.terrain_slope = row.get('terrain_slope')
                    building.has_basement = row.get('has_basement', False)
                    building.updated_at = datetime.utcnow()
                    action = 'update'
                
                # Log action
                self._log_action(session, 'building', idx, action, user=user)
                saved_count += 1
            
        self.logger.info(f"Saved {saved_count} buildings")
        return saved_count
    
    def save_roads(self, roads_gdf, user='system'):
        """Save or update roads from GeoDataFrame"""
        session = self.get_session()
        saved_count = 0
        
        try:
            for idx, row in roads_gdf.iterrows():
                road = session.query(Road).filter_by(id=idx).first()
                
                if road is None:
                    road = Road(
                        id=idx,
                        geometry_wkt=row.geometry.wkt,
                        name=row.get('name', ''),
                        road_type=row.get('type'),
                        hierarchy_level=row.get('hierarchy', 3),
                        one_way=row.get('oneway', False),
                        surface=row.get('surface'),
                        length=row.geometry.length,
                        topology_corrected=row.get('topology_corrected', False),
                        quality_score=row.get('quality_score')
                    )
                    session.add(road)
                else:
                    road.geometry_wkt = row.geometry.wkt
                    road.name = row.get('name', '')
                    road.road_type = row.get('type')
                    road.length = row.geometry.length
                    road.topology_corrected = row.get('topology_corrected', False)
                    road.quality_score = row.get('quality_score')
                    road.updated_at = datetime.utcnow()
                
                saved_count += 1
            
            session.commit()
            QgsMessageLog.logMessage(f"Saved {saved_count} roads", 'Urban Address Manager', Qgis.Info)
            return saved_count
            
        except Exception as e:
            session.rollback()
            QgsMessageLog.logMessage(f"Error saving roads: {str(e)}", 'Urban Address Manager', Qgis.Critical)
            raise
        finally:
            session.close()
    
    def save_addresses(self, buildings_gdf, user='system'):
        """Save or update addresses from GeoDataFrame"""
        session = self.get_session()
        saved_count = 0
        
        try:
            for idx, row in buildings_gdf.iterrows():
                # Skip if no address
                if not row.get('full_address'):
                    continue
                
                address = session.query(Address).filter_by(building_id=idx).first()
                
                entrance = row.get('entrance_point')
                entrance_x = entrance.x if entrance else None
                entrance_y = entrance.y if entrance else None
                
                if address is None:
                    address = Address(
                        building_id=idx,
                        road_id=row.get('road_id'),
                        house_number=row.get('house_number'),
                        street_name=row.get('street_name'),
                        postal_code=row.get('postal_code'),
                        city=row.get('city'),
                        full_address=row.get('full_address'),
                        entrance_x=entrance_x,
                        entrance_y=entrance_y,
                        road_distance=row.get('road_distance'),
                        too_far_from_road=row.get('too_far', False),
                        validated=False,
                        manually_edited=False
                    )
                    session.add(address)
                    self._log_action(session, 'address', None, 'create', 
                                   address_id=idx, user=user)
                else:
                    # Log changes
                    changes = {}
                    if address.house_number != row.get('house_number'):
                        changes['house_number'] = (address.house_number, row.get('house_number'))
                    if address.street_name != row.get('street_name'):
                        changes['street_name'] = (address.street_name, row.get('street_name'))
                    if address.postal_code != row.get('postal_code'):
                        changes['postal_code'] = (address.postal_code, row.get('postal_code'))
                    
                    # Update
                    address.road_id = row.get('road_id')
                    address.house_number = row.get('house_number')
                    address.street_name = row.get('street_name')
                    address.postal_code = row.get('postal_code')
                    address.city = row.get('city')
                    address.full_address = row.get('full_address')
                    address.entrance_x = entrance_x
                    address.entrance_y = entrance_y
                    address.road_distance = row.get('road_distance')
                    address.too_far_from_road = row.get('too_far', False)
                    address.updated_at = datetime.utcnow()
                    
                    # Log changes
                    for field, (old_val, new_val) in changes.items():
                        self._log_action(session, 'address', address.id, 'update',
                                       field_name=field, old_value=str(old_val),
                                       new_value=str(new_val), user=user)
                
                saved_count += 1
            
            session.commit()
            QgsMessageLog.logMessage(f"Saved {saved_count} addresses", 'Urban Address Manager', Qgis.Info)
            return saved_count
            
        except Exception as e:
            session.rollback()
            QgsMessageLog.logMessage(f"Error saving addresses: {str(e)}", 'Urban Address Manager', Qgis.Critical)
            raise
        finally:
            session.close()
    
    def update_address_manually(self, address_id, updates, user='user'):
        """Update an address manually and log the change"""
        session = self.get_session()
        
        try:
            address = session.query(Address).filter_by(id=address_id).first()
            
            if address is None:
                raise ValueError(f"Address {address_id} not found")
            
            # Apply updates and log changes
            for field, new_value in updates.items():
                if hasattr(address, field):
                    old_value = getattr(address, field)
                    setattr(address, field, new_value)
                    
                    # Log the change
                    self._log_action(session, 'address', address_id, 'update',
                                   field_name=field, old_value=str(old_value),
                                   new_value=str(new_value), user=user,
                                   comment='Manual edit')
            
            address.manually_edited = True
            address.updated_at = datetime.utcnow()
            
            # Rebuild full address
            address.full_address = self._build_address_string(address)
            
            session.commit()
            QgsMessageLog.logMessage(f"Address {address_id} updated manually", 'Urban Address Manager', Qgis.Info)
            return True
            
        except Exception as e:
            session.rollback()
            QgsMessageLog.logMessage(f"Error updating address: {str(e)}", 'Urban Address Manager', Qgis.Critical)
            raise
        finally:
            session.close()
    
    def get_all_addresses(self):
        """Retrieve all addresses"""
        session = self.get_session()
        try:
            addresses = session.query(Address).all()
            return addresses
        finally:
            session.close()
    
    def get_address_by_building_id(self, building_id):
        """Get address for a specific building"""
        session = self.get_session()
        try:
            address = session.query(Address).filter_by(building_id=building_id).first()
            return address
        finally:
            session.close()
    
    def get_audit_log(self, entity_type=None, entity_id=None, limit=100):
        """Retrieve audit log entries"""
        session = self.get_session()
        try:
            query = session.query(AuditLog)
            
            if entity_type:
                query = query.filter_by(entity_type=entity_type)
            if entity_id:
                query = query.filter_by(entity_id=entity_id)
            
            logs = query.order_by(AuditLog.timestamp.desc()).limit(limit).all()
            return logs
        finally:
            session.close()
    
    def search_addresses(self, search_term):
        """Search addresses by partial match"""
        session = self.get_session()
        try:
            addresses = session.query(Address).filter(
                or_(
                    Address.full_address.like(f'%{search_term}%'),
                    Address.street_name.like(f'%{search_term}%'),
                    Address.postal_code.like(f'%{search_term}%')
                )
            ).all()
            return addresses
        finally:
            session.close()
    
    def get_statistics(self):
        """Get database statistics"""
        session = self.get_session()
        try:
            stats = {
                'total_buildings': session.query(Building).count(),
                'total_roads': session.query(Road).count(),
                'total_addresses': session.query(Address).count(),
                'validated_addresses': session.query(Address).filter_by(validated=True).count(),
                'manually_edited': session.query(Address).filter_by(manually_edited=True).count(),
                'conflicts': session.query(Address).filter_by(conflict=True).count(),
                'too_far': session.query(Address).filter_by(too_far_from_road=True).count()
            }
            return stats
        finally:
            session.close()
    
    def _log_action(self, session, entity_type, entity_id, action, 
                   field_name=None, old_value=None, new_value=None,
                   address_id=None, user='system', comment=None):
        """Log an action to audit trail"""
        log_entry = AuditLog(
            entity_type=entity_type,
            entity_id=entity_id,
            address_id=address_id,
            action=action,
            field_name=field_name,
            old_value=old_value,
            new_value=new_value,
            user=user,
            comment=comment
        )
        session.add(log_entry)
    
    def _build_address_string(self, address):
        """Build full address string from components"""
        parts = []
        
        if address.house_number:
            parts.append(str(address.house_number))
        if address.street_name:
            parts.append(address.street_name)
        if address.postal_code:
            parts.append(address.postal_code)
        if address.city:
            parts.append(address.city)
        
        return ', '.join(parts) if parts else None
    
    def export_to_geojson(self, output_path):
        """Export addresses to GeoJSON"""
        import json
        session = self.get_session()
        
        try:
            addresses = session.query(Address).join(Building).all()
            
            features = []
            for address in addresses:
                building_geom = wkt.loads(address.building.geometry_wkt)
                
                feature = {
                    'type': 'Feature',
                    'geometry': mapping(building_geom),
                    'properties': {
                        'address_id': address.id,
                        'building_id': address.building_id,
                        'house_number': address.house_number,
                        'street_name': address.street_name,
                        'postal_code': address.postal_code,
                        'city': address.city,
                        'full_address': address.full_address,
                        'validated': address.validated,
                        'manually_edited': address.manually_edited
                    }
                }
                features.append(feature)
            
            geojson = {
                'type': 'FeatureCollection',
                'features': features
            }
            
            with open(output_path, 'w') as f:
                json.dump(geojson, f, indent=2)
            
            QgsMessageLog.logMessage(f"Exported {len(features)} addresses to {output_path}", 
                                    'Urban Address Manager', Qgis.Info)
            return True
            
        except Exception as e:
            QgsMessageLog.logMessage(f"Export error: {str(e)}", 'Urban Address Manager', Qgis.Critical)
            return False
        finally:
            session.close()
