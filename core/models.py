"""
Database models for Urban Address Manager
"""
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from datetime import datetime

Base = declarative_base()


class Building(Base):
    """Building model"""
    __tablename__ = 'buildings'
    
    id = Column(Integer, primary_key=True)
    geometry_wkt = Column(Text, nullable=False)
    centroid_x = Column(Float)
    centroid_y = Column(Float)
    height = Column(Float)
    floors = Column(Integer)
    elevation = Column(Float)
    terrain_slope = Column(Float)
    has_basement = Column(Boolean, default=False)
    building_type = Column(String(50))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    address = relationship("Address", back_populates="building", uselist=False)
    audit_logs = relationship("AuditLog", back_populates="building")
    
    def __repr__(self):
        return f"<Building(id={self.id}, floors={self.floors})>"


class Road(Base):
    """Road model"""
    __tablename__ = 'roads'
    
    id = Column(Integer, primary_key=True)
    geometry_wkt = Column(Text, nullable=False)
    name = Column(String(200))
    road_type = Column(String(50))
    hierarchy_level = Column(Integer, default=3)
    one_way = Column(Boolean, default=False)
    direction = Column(String(20))
    surface = Column(String(50))
    length = Column(Float)
    topology_corrected = Column(Boolean, default=False)
    quality_score = Column(Float)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    addresses = relationship("Address", back_populates="road")
    
    def __repr__(self):
        return f"<Road(id={self.id}, name='{self.name}')>"


class Address(Base):
    """Address model"""
    __tablename__ = 'addresses'
    
    id = Column(Integer, primary_key=True)
    building_id = Column(Integer, ForeignKey('buildings.id'), unique=True)
    road_id = Column(Integer, ForeignKey('roads.id'))
    
    # Address components
    house_number = Column(Integer)
    house_number_suffix = Column(String(10))
    street_name = Column(String(200))
    block_name = Column(String(100))
    postal_code = Column(String(20))
    city = Column(String(100))
    municipality = Column(String(100))
    
    # Full formatted address
    full_address = Column(Text)
    
    # Spatial info
    entrance_x = Column(Float)
    entrance_y = Column(Float)
    road_distance = Column(Float)
    road_side = Column(String(10))
    
    # Quality flags
    validated = Column(Boolean, default=False)
    manually_edited = Column(Boolean, default=False)
    conflict = Column(Boolean, default=False)
    too_far_from_road = Column(Boolean, default=False)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    building = relationship("Building", back_populates="address")
    road = relationship("Road", back_populates="addresses")
    audit_logs = relationship("AuditLog", back_populates="address")
    
    def __repr__(self):
        return f"<Address(id={self.id}, full_address='{self.full_address}')>"


class AuditLog(Base):
    """Audit log for tracking changes"""
    __tablename__ = 'audit_logs'
    
    id = Column(Integer, primary_key=True)
    entity_type = Column(String(50), nullable=False)  # 'building', 'road', 'address'
    entity_id = Column(Integer, nullable=False)
    building_id = Column(Integer, ForeignKey('buildings.id'), nullable=True)
    address_id = Column(Integer, ForeignKey('addresses.id'), nullable=True)
    
    action = Column(String(50), nullable=False)  # 'create', 'update', 'delete'
    field_name = Column(String(100))
    old_value = Column(Text)
    new_value = Column(Text)
    
    user = Column(String(100))
    timestamp = Column(DateTime, default=datetime.utcnow)
    comment = Column(Text)
    
    # Relationships
    building = relationship("Building", back_populates="audit_logs")
    address = relationship("Address", back_populates="audit_logs")
    
    def __repr__(self):
        return f"<AuditLog(id={self.id}, action='{self.action}', entity_type='{self.entity_type}')>"


class PostalZone(Base):
    """Postal code zone model"""
    __tablename__ = 'postal_zones'
    
    id = Column(Integer, primary_key=True)
    postal_code = Column(String(20), unique=True, nullable=False)
    geometry_wkt = Column(Text, nullable=False)
    city = Column(String(100))
    municipality = Column(String(100))
    created_at = Column(DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f"<PostalZone(postal_code='{self.postal_code}', city='{self.city}')>"


class Configuration(Base):
    """Configuration settings"""
    __tablename__ = 'configuration'
    
    id = Column(Integer, primary_key=True)
    key = Column(String(100), unique=True, nullable=False)
    value = Column(Text)
    description = Column(Text)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f"<Configuration(key='{self.key}')>"
