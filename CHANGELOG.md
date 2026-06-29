# Changelog

All notable changes to Urban Address Manager will be documented in this file.

## [1.1.0] - 2026-02-13

### Added
- **External Database Export** - Major new feature
  - Direct export to PostgreSQL, MySQL, SQL Server, Oracle databases
  - Support for both local and remote database servers
  - Connection profile management (save/load connection details)
  - Auto-create tables with proper schema
  - Multiple export modes: append, replace, fail-if-exists
  - Schema support for PostgreSQL and Oracle
  - Connection testing before export
  - Secure password handling (not saved in profiles)
- **Database Drivers** added to requirements:
  - psycopg2-binary for PostgreSQL
  - pymysql for MySQL/MariaDB
  - pyodbc for SQL Server
  - cx-Oracle for Oracle
- **New Documentation**:
  - EXTERNAL_DATABASE_GUIDE.md - Comprehensive guide for database export
  - Updated README with database export instructions
  - Updated example workflow with database export example

### Changed
- GUI enhanced with new "Export to External Database" section in Database tab
- Status indicators show connection state
- Profile dropdown for quick connection reuse

### Technical
- New module: `core/external_db_connector.py`
- SQLAlchemy-based connection management
- Support for connection strings and various authentication methods

## [1.0.0] - 2026-02-13

### Added
- Initial release of Urban Address Manager
- Road topology correction engine
  - Dangle detection and fixing
  - Overshoot and undershoot correction
  - Duplicate removal
  - Intersection splitting
  - Pseudo-node detection
  - Quality scoring (0-100%)
- Address assignment engine
  - Nearest road determination
  - Building orientation analysis
  - Entrance point calculation
  - Sequential house numbering (odd/even)
  - DEM integration for elevation
  - Floor calculation from height/elevation
  - Basement detection via terrain slope
  - Postal code spatial assignment
- Database management
  - SQLite backend with SQLAlchemy ORM
  - Full audit trail
  - Change tracking
  - User attribution
  - Buildings, roads, addresses, postal zones tables
- Interactive GUI
  - 5-tab interface
  - Data input wizard
  - Topology correction settings
  - Address assignment configuration
  - Manual editing interface
  - Search and filter
  - Database statistics
  - Export functionality
- Validation utilities
  - House number format validation
  - Postal code validation (US, UK, CA, DE, FR)
  - Street name validation
  - Duplicate detection
  - Numbering gap analysis
  - Correction suggestions
- Export capabilities
  - GeoJSON export
  - CSV export
  - Shapefile support via QGIS
- Documentation
  - Complete README
  - Installation guide
  - Quick start tutorial
  - API examples
  - Test suite
- Example workflow script
- Comprehensive test suite

### Technical Details
- Built for QGIS 3.0+
- Python 3.7+ compatibility
- Dependencies: GeoPandas, Shapely, NetworkX, Rasterio, SQLAlchemy

### Known Limitations
- Icon placeholder (user needs to add icon.png)
- Single-user database (multi-user in future)
- Limited to 2D analysis (3D buildings in future)
- No web interface (planned for future)

### Future Roadmap
- v1.1: Multi-user database support
- v1.2: Machine learning address prediction
- v1.3: Web-based interface
- v2.0: 3D building support
- v2.1: National registry integration
- v2.2: Mobile app companion

---

## Version Numbering

This project follows [Semantic Versioning](https://semver.org/):
- MAJOR version for incompatible API changes
- MINOR version for new functionality (backwards compatible)
- PATCH version for backwards compatible bug fixes
