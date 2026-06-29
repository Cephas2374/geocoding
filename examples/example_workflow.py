"""
Example script demonstrating programmatic usage of Urban Address Manager
"""

import sys
import os

# Add plugin to path if running standalone
plugin_path = os.path.dirname(os.path.abspath(__file__))
if plugin_path not in sys.path:
    sys.path.insert(0, plugin_path)

import geopandas as gpd
from core.topology_corrector import TopologyCorrector
from core.address_assigner import AddressAssigner
from core.database_manager import DatabaseManager
from core.external_db_connector import ExternalDatabaseConnector


def main():
    """
    Example workflow: Load data, correct topology, assign addresses, save to database
    """
    
    print("=" * 60)
    print("Urban Address Manager - Example Workflow")
    print("=" * 60)
    
    # Configuration
    BUILDINGS_FILE = "examples/data/buildings.geojson"
    ROADS_FILE = "examples/data/roads.geojson"
    POSTAL_ZONES_FILE = "examples/data/postal_zones.geojson"  # Optional
    DEM_FILE = "examples/data/elevation.tif"  # Optional
    DB_PATH = "data/urban_addresses.db"
    
    # Step 1: Load data
    print("\n[1/6] Loading data...")
    
    try:
        buildings_gdf = gpd.read_file(BUILDINGS_FILE)
        print(f"  ✓ Loaded {len(buildings_gdf)} buildings")
    except FileNotFoundError:
        print(f"  ✗ Buildings file not found: {BUILDINGS_FILE}")
        print("  Create sample data or point to your own GeoJSON file")
        return
    
    try:
        roads_gdf = gpd.read_file(ROADS_FILE)
        print(f"  ✓ Loaded {len(roads_gdf)} roads")
    except FileNotFoundError:
        print(f"  ✗ Roads file not found: {ROADS_FILE}")
        return
    
    # Optional: postal zones
    postal_zones_gdf = None
    if os.path.exists(POSTAL_ZONES_FILE):
        postal_zones_gdf = gpd.read_file(POSTAL_ZONES_FILE)
        print(f"  ✓ Loaded {len(postal_zones_gdf)} postal zones")
    
    # Optional: DEM
    dem_path = None
    if os.path.exists(DEM_FILE):
        dem_path = DEM_FILE
        print(f"  ✓ DEM file found")
    
    # Step 2: Correct road topology
    print("\n[2/6] Correcting road topology...")
    
    corrector = TopologyCorrector(
        snap_tolerance=0.0001,
        angle_tolerance=15
    )
    
    corrected_roads_gdf, quality_score, corrections_log = corrector.correct_road_network(roads_gdf)
    
    print(f"  ✓ Topology corrected! Quality score: {quality_score:.2f}%")
    print(f"  Corrections applied:")
    for log_entry in corrections_log:
        print(f"    • {log_entry}")
    
    # Step 3: Assign addresses
    print("\n[3/6] Assigning addresses...")
    
    config = {
        'max_building_road_distance': 100.0
    }
    
    assigner = AddressAssigner(config)
    
    addressed_buildings_gdf, quality_stats = assigner.assign_addresses(
        buildings_gdf,
        corrected_roads_gdf,
        postal_zones_gdf,
        dem_path
    )
    
    print(f"  ✓ Addresses assigned!")
    print(f"  Statistics:")
    print(f"    Total buildings: {quality_stats['total']}")
    print(f"    Addressed: {quality_stats['addressed']}")
    print(f"    Unaddressed: {quality_stats['unaddressed']}")
    print(f"    Too far from road: {quality_stats['too_far']}")
    print(f"    Duplicates: {quality_stats['duplicates']}")
    print(f"    Coverage: {quality_stats['coverage_percent']:.1f}%")
    
    # Step 4: Initialize database
    print("\n[4/6] Initializing database...")
    
    db_manager = DatabaseManager(DB_PATH)
    print(f"  ✓ Database ready: {DB_PATH}")
    
    # Step 5: Save to database
    print("\n[5/6] Saving to database...")
    
    roads_saved = db_manager.save_roads(corrected_roads_gdf, user='example_script')
    print(f"  ✓ Saved {roads_saved} roads")
    
    buildings_saved = db_manager.save_buildings(addressed_buildings_gdf, user='example_script')
    print(f"  ✓ Saved {buildings_saved} buildings")
    
    addresses_saved = db_manager.save_addresses(addressed_buildings_gdf, user='example_script')
    print(f"  ✓ Saved {addresses_saved} addresses")
    
    # Step 6: Export results
    print("\n[6/6] Exporting results...")
    
    output_file = "output/addresses.geojson"
    os.makedirs("output", exist_ok=True)
    
    db_manager.export_to_geojson(output_file)
    print(f"  ✓ Exported to: {output_file}")
    
    # Optional: Export to external database
    print("\n[OPTIONAL] Export to External Database")
    print("  Uncomment and configure to export to PostgreSQL/MySQL/etc.")
    
    # Uncomment and configure for external database export:
    """
    external_db = ExternalDatabaseConnector()
    
    # Build connection string
    conn_str = external_db.build_connection_string(
        db_type='postgresql',
        host='localhost',
        port=5432,
        database='urban_gis',
        username='postgres',
        password='your_password',
        schema='public'
    )
    
    # Connect
    if external_db.connect(conn_str, 'postgresql'):
        print("  ✓ Connected to PostgreSQL database")
        
        # Create table if needed
        external_db.create_address_table(table_name='addresses', schema='public')
        
        # Export addresses
        success, count, message = external_db.export_addresses(
            addressed_buildings_gdf,
            table_name='addresses',
            schema='public',
            mode='append'
        )
        
        if success:
            print(f"  ✓ Exported {count} addresses to external database")
        else:
            print(f"  ✗ Export failed: {message}")
        
        # Disconnect
        external_db.disconnect()
    """
    
    # Display summary
    print("\n" + "=" * 60)
    print("WORKFLOW COMPLETE!")
    print("=" * 60)
    
    stats = db_manager.get_statistics()
    print("\nDatabase Summary:")
    print(f"  Total Buildings: {stats['total_buildings']}")
    print(f"  Total Roads: {stats['total_roads']}")
    print(f"  Total Addresses: {stats['total_addresses']}")
    print(f"  Validated: {stats['validated_addresses']}")
    print(f"  Manually Edited: {stats['manually_edited']}")
    print(f"  Conflicts: {stats['conflicts']}")
    
    print("\nNext steps:")
    print("  1. Review output file: output/addresses.geojson")
    print("  2. Load in QGIS for visualization")
    print("  3. Use database for further analysis")
    print("  4. Export to other formats as needed")
    

def create_sample_data():
    """
    Create minimal sample data for testing
    """
    print("\nCreating sample data...")
    
    from shapely.geometry import Polygon, LineString
    
    # Create sample buildings
    buildings = [
        Polygon([(0, 0), (0, 10), (10, 10), (10, 0)]),
        Polygon([(15, 0), (15, 10), (25, 10), (25, 0)]),
        Polygon([(30, 0), (30, 10), (40, 10), (40, 0)]),
        Polygon([(0, 15), (0, 25), (10, 25), (10, 15)]),
        Polygon([(15, 15), (15, 25), (25, 25), (25, 15)]),
    ]
    
    buildings_gdf = gpd.GeoDataFrame(
        {'type': ['residential'] * len(buildings)},
        geometry=buildings,
        crs='EPSG:32633'  # UTM Zone 33N
    )
    
    # Create sample roads
    roads = [
        LineString([(0, 5), (50, 5)]),
        LineString([(0, 20), (50, 20)]),
        LineString([(5, 0), (5, 30)]),
        LineString([(20, 0), (20, 30)]),
    ]
    
    road_names = ['Main Street', 'Oak Avenue', '1st Street', '2nd Street']
    
    roads_gdf = gpd.GeoDataFrame(
        {'name': road_names, 'type': ['residential'] * len(roads)},
        geometry=roads,
        crs='EPSG:32633'
    )
    
    # Save sample data
    os.makedirs('examples/data', exist_ok=True)
    buildings_gdf.to_file('examples/data/buildings.geojson', driver='GeoJSON')
    roads_gdf.to_file('examples/data/roads.geojson', driver='GeoJSON')
    
    print("✓ Sample data created:")
    print("  - examples/data/buildings.geojson")
    print("  - examples/data/roads.geojson")


if __name__ == '__main__':
    # Uncomment to create sample data first
    # create_sample_data()
    
    # Run main workflow
    main()
