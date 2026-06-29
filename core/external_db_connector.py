"""
External database connector for exporting addresses to existing databases
Supports PostgreSQL, MySQL, SQL Server, Oracle
"""
from sqlalchemy import create_engine, MetaData, Table, Column, Integer, String, Float, Boolean, DateTime, Text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker
from qgis.core import QgsMessageLog, Qgis
import json
from datetime import datetime


class ExternalDatabaseConnector:
    """Manages connections and exports to external databases"""
    
    SUPPORTED_DATABASES = {
        'postgresql': 'PostgreSQL',
        'mysql': 'MySQL/MariaDB',
        'mssql': 'Microsoft SQL Server',
        'oracle': 'Oracle Database',
        'sqlite': 'SQLite (Remote)'
    }
    
    def __init__(self):
        """Initialize connector"""
        self.engine = None
        self.connection = None
        self.db_type = None
        self.connection_string = None
    
    def build_connection_string(self, db_type, host, port, database, username, password, **kwargs):
        """
        Build database connection string
        
        Args:
            db_type: Database type (postgresql, mysql, mssql, oracle, sqlite)
            host: Server hostname or IP
            port: Port number
            database: Database name
            username: Username
            password: Password
            **kwargs: Additional connection parameters
        
        Returns:
            Connection string
        """
        if db_type == 'postgresql':
            default_port = port or 5432
            conn_str = f"postgresql+psycopg2://{username}:{password}@{host}:{default_port}/{database}"
            if kwargs.get('schema'):
                conn_str += f"?options=-c%20search_path={kwargs['schema']}"
        
        elif db_type == 'mysql':
            default_port = port or 3306
            conn_str = f"mysql+pymysql://{username}:{password}@{host}:{default_port}/{database}"
            if kwargs.get('charset'):
                conn_str += f"?charset={kwargs['charset']}"
            else:
                conn_str += "?charset=utf8mb4"
        
        elif db_type == 'mssql':
            default_port = port or 1433
            driver = kwargs.get('driver', 'ODBC Driver 17 for SQL Server')
            conn_str = f"mssql+pyodbc://{username}:{password}@{host}:{default_port}/{database}?driver={driver}"
        
        elif db_type == 'oracle':
            default_port = port or 1521
            # Oracle uses SID or Service Name
            sid = kwargs.get('sid', database)
            conn_str = f"oracle+cx_oracle://{username}:{password}@{host}:{default_port}/?service_name={sid}"
        
        elif db_type == 'sqlite':
            # Remote SQLite via file path or network path
            conn_str = f"sqlite:///{database}"
        
        else:
            raise ValueError(f"Unsupported database type: {db_type}")
        
        return conn_str
    
    def test_connection(self, connection_string, db_type):
        """
        Test database connection
        
        Returns:
            (success: bool, message: str)
        """
        try:
            test_engine = create_engine(connection_string, echo=False)
            
            # Try to connect
            with test_engine.connect() as conn:
                # Execute a simple query
                if db_type == 'postgresql':
                    result = conn.execute("SELECT version()")
                elif db_type == 'mysql':
                    result = conn.execute("SELECT VERSION()")
                elif db_type == 'mssql':
                    result = conn.execute("SELECT @@VERSION")
                elif db_type == 'oracle':
                    result = conn.execute("SELECT * FROM v$version WHERE rownum = 1")
                else:
                    result = conn.execute("SELECT 1")
                
                version = result.fetchone()
                test_engine.dispose()
                
                return True, f"Connection successful! Database version: {version[0][:100]}"
        
        except SQLAlchemyError as e:
            return False, f"Connection failed: {str(e)}"
        except Exception as e:
            return False, f"Error: {str(e)}"
    
    def connect(self, connection_string, db_type):
        """
        Connect to external database
        
        Args:
            connection_string: SQLAlchemy connection string
            db_type: Database type identifier
        
        Returns:
            bool: Success status
        """
        try:
            self.engine = create_engine(connection_string, echo=False, pool_pre_ping=True)
            self.connection = self.engine.connect()
            self.db_type = db_type
            self.connection_string = connection_string
            
            QgsMessageLog.logMessage(
                f"Connected to {db_type} database",
                'Urban Address Manager',
                Qgis.Info
            )
            
            return True
        
        except Exception as e:
            QgsMessageLog.logMessage(
                f"Failed to connect: {str(e)}",
                'Urban Address Manager',
                Qgis.Critical
            )
            return False
    
    def disconnect(self):
        """Disconnect from database"""
        if self.connection:
            self.connection.close()
            self.connection = None
        
        if self.engine:
            self.engine.dispose()
            self.engine = None
        
        QgsMessageLog.logMessage(
            "Disconnected from external database",
            'Urban Address Manager',
            Qgis.Info
        )
    
    def create_address_table(self, table_name='addresses', schema=None, overwrite=False):
        """
        Create address table in external database
        
        Args:
            table_name: Name of table to create
            schema: Schema name (for PostgreSQL, Oracle)
            overwrite: Whether to drop existing table
        
        Returns:
            bool: Success status
        """
        try:
            metadata = MetaData()
            
            # Define table structure
            address_table = Table(
                table_name,
                metadata,
                Column('id', Integer, primary_key=True, autoincrement=True),
                Column('building_id', Integer),
                Column('house_number', Integer),
                Column('house_number_suffix', String(10)),
                Column('street_name', String(200)),
                Column('postal_code', String(20)),
                Column('city', String(100)),
                Column('municipality', String(100)),
                Column('full_address', Text),
                Column('latitude', Float),
                Column('longitude', Float),
                Column('entrance_x', Float),
                Column('entrance_y', Float),
                Column('building_geometry', Text),  # WKT format
                Column('floors', Integer),
                Column('elevation', Float),
                Column('validated', Boolean, default=False),
                Column('manually_edited', Boolean, default=False),
                Column('source', String(50), default='Urban Address Manager'),
                Column('created_at', DateTime, default=datetime.utcnow),
                Column('updated_at', DateTime, default=datetime.utcnow),
                schema=schema
            )
            
            # Drop if exists and overwrite=True
            if overwrite:
                address_table.drop(self.engine, checkfirst=True)
            
            # Create table
            address_table.create(self.engine, checkfirst=True)
            
            full_table_name = f"{schema}.{table_name}" if schema else table_name
            QgsMessageLog.logMessage(
                f"Table '{full_table_name}' created successfully",
                'Urban Address Manager',
                Qgis.Info
            )
            
            return True
        
        except Exception as e:
            QgsMessageLog.logMessage(
                f"Failed to create table: {str(e)}",
                'Urban Address Manager',
                Qgis.Critical
            )
            return False
    
    def export_addresses(self, addressed_buildings_gdf, table_name='addresses', 
                        schema=None, mode='append'):
        """
        Export addresses to external database
        
        Args:
            addressed_buildings_gdf: GeoDataFrame with addressed buildings
            table_name: Target table name
            schema: Schema name (optional)
            mode: 'append', 'replace', or 'fail'
        
        Returns:
            (success: bool, count: int, message: str)
        """
        try:
            if not self.engine:
                return False, 0, "Not connected to database"
            
            # Prepare data for export
            export_data = []
            
            for idx, row in addressed_buildings_gdf.iterrows():
                # Skip if no address
                if not row.get('full_address'):
                    continue
                
                # Get coordinates
                centroid = row.geometry.centroid
                lat, lon = None, None
                
                # Try to get lat/lon (assuming data is in a projected CRS)
                try:
                    lat = centroid.y
                    lon = centroid.x
                except:
                    pass
                
                # Get entrance point
                entrance = row.get('entrance_point')
                entrance_x = entrance.x if entrance else None
                entrance_y = entrance.y if entrance else None
                
                record = {
                    'building_id': int(idx),
                    'house_number': int(row.get('house_number')) if row.get('house_number') else None,
                    'house_number_suffix': row.get('house_number_suffix'),
                    'street_name': row.get('street_name'),
                    'postal_code': row.get('postal_code'),
                    'city': row.get('city'),
                    'municipality': row.get('municipality'),
                    'full_address': row.get('full_address'),
                    'latitude': lat,
                    'longitude': lon,
                    'entrance_x': entrance_x,
                    'entrance_y': entrance_y,
                    'building_geometry': row.geometry.wkt,
                    'floors': int(row.get('floors')) if row.get('floors') else None,
                    'elevation': float(row.get('elevation')) if row.get('elevation') else None,
                    'validated': bool(row.get('validated', False)),
                    'manually_edited': bool(row.get('manually_edited', False)),
                    'source': 'Urban Address Manager',
                    'created_at': datetime.utcnow(),
                    'updated_at': datetime.utcnow()
                }
                
                export_data.append(record)
            
            if not export_data:
                return False, 0, "No addresses to export"
            
            # Convert to DataFrame and export
            import pandas as pd
            df = pd.DataFrame(export_data)
            
            # Export based on mode
            if_exists = mode if mode in ['append', 'replace', 'fail'] else 'append'
            
            full_table_name = f"{schema}.{table_name}" if schema else table_name
            
            df.to_sql(
                table_name,
                self.engine,
                schema=schema,
                if_exists=if_exists,
                index=False,
                method='multi',
                chunksize=1000
            )
            
            count = len(export_data)
            
            QgsMessageLog.logMessage(
                f"Exported {count} addresses to {full_table_name}",
                'Urban Address Manager',
                Qgis.Info
            )
            
            return True, count, f"Successfully exported {count} addresses"
        
        except Exception as e:
            error_msg = f"Export failed: {str(e)}"
            QgsMessageLog.logMessage(error_msg, 'Urban Address Manager', Qgis.Critical)
            return False, 0, error_msg
    
    def get_table_list(self, schema=None):
        """
        Get list of tables in database
        
        Returns:
            List of table names
        """
        try:
            from sqlalchemy import inspect
            
            inspector = inspect(self.engine)
            
            if schema:
                tables = inspector.get_table_names(schema=schema)
            else:
                tables = inspector.get_table_names()
            
            return tables
        
        except Exception as e:
            QgsMessageLog.logMessage(
                f"Failed to get table list: {str(e)}",
                'Urban Address Manager',
                Qgis.Warning
            )
            return []
    
    def get_schema_list(self):
        """
        Get list of schemas (for PostgreSQL, Oracle)
        
        Returns:
            List of schema names
        """
        try:
            from sqlalchemy import inspect
            
            inspector = inspect(self.engine)
            
            if self.db_type in ['postgresql', 'oracle']:
                schemas = inspector.get_schema_names()
                return schemas
            else:
                return []
        
        except Exception as e:
            QgsMessageLog.logMessage(
                f"Failed to get schema list: {str(e)}",
                'Urban Address Manager',
                Qgis.Warning
            )
            return []
    
    def table_exists(self, table_name, schema=None):
        """Check if table exists"""
        try:
            from sqlalchemy import inspect
            
            inspector = inspect(self.engine)
            return inspector.has_table(table_name, schema=schema)
        
        except:
            return False
    
    def save_connection_profile(self, profile_name, connection_info):
        """
        Save database connection profile for reuse
        
        Args:
            profile_name: Name for this profile
            connection_info: Dict with connection details (password will be encrypted)
        
        Returns:
            bool: Success status
        """
        try:
            from qgis.PyQt.QtCore import QSettings
            
            settings = QSettings('UrbanPlanning', 'AddressManager')
            
            # Don't save password in plain text - user will need to re-enter
            safe_info = connection_info.copy()
            safe_info['password'] = '***'  # Placeholder
            
            settings.setValue(f'db_profiles/{profile_name}', json.dumps(safe_info))
            
            return True
        
        except Exception as e:
            QgsMessageLog.logMessage(
                f"Failed to save profile: {str(e)}",
                'Urban Address Manager',
                Qgis.Warning
            )
            return False
    
    def load_connection_profile(self, profile_name):
        """Load saved connection profile"""
        try:
            from qgis.PyQt.QtCore import QSettings
            
            settings = QSettings('UrbanPlanning', 'AddressManager')
            profile_json = settings.value(f'db_profiles/{profile_name}')
            
            if profile_json:
                return json.loads(profile_json)
            else:
                return None
        
        except Exception as e:
            QgsMessageLog.logMessage(
                f"Failed to load profile: {str(e)}",
                'Urban Address Manager',
                Qgis.Warning
            )
            return None
    
    def get_saved_profiles(self):
        """Get list of saved connection profile names"""
        try:
            from qgis.PyQt.QtCore import QSettings
            
            settings = QSettings('UrbanPlanning', 'AddressManager')
            settings.beginGroup('db_profiles')
            profiles = settings.childKeys()
            settings.endGroup()
            
            return profiles
        
        except:
            return []
