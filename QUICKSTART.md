# Quick Start Guide

## 5-Minute Tutorial

This guide will walk you through a complete workflow from loading data to exporting addresses.

## Sample Data

For this tutorial, you'll need:
- Building polygons layer
- Road network layer

### Get Sample Data

Download OpenStreetMap data for your area:

1. Go to https://www.openstreetmap.org/
2. Navigate to your area of interest
3. Click "Export"
4. Select "Overpass API" for complex queries

Or use QGIS QuickOSM plugin:
```
Plugins → Manage and Install Plugins → Search "QuickOSM" → Install
Vector → QuickOSM → Quick Query
  Key: building
  In: [your city name]
  Run query
```

## Step-by-Step Workflow

### 1. Load Plugin (30 seconds)

1. Open QGIS
2. Click Urban Address Manager toolbar button
3. Plugin dialog opens

### 2. Load Your Data (1 minute)

1. In **"1. Data Input"** tab:
   - Buildings Layer: Select your building polygons
   - Roads Layer: Select your road network
   - Click **"Load Data"**

2. You should see confirmation: "✓ Loaded: X buildings, Y roads"

### 3. Correct Road Topology (1 minute)

1. Switch to **"2. Topology"** tab
2. Keep default settings:
   - Snap Tolerance: 0.0001
   - Angle Tolerance: 15
3. Click **"Correct Road Topology"**
4. Wait for processing
5. Check quality score (aim for >80%)

**Results shown:**
```
Topology Correction Complete!

Quality Score: 92.5%

Corrections Applied:
  • Removed 3 duplicate roads
  • Fixed 12 dangle endpoints
  • Fixed 8 undershoots
  • Split roads at 45 intersections
```

### 4. Assign Addresses (1 minute)

1. Switch to **"3. Addresses"** tab
2. Set Max Building-Road Distance: 100 meters
3. Click **"Assign Addresses"**
4. Wait for processing

**Results shown:**
```
Address Assignment Complete!

Total Buildings: 450
Addressed: 432
Unaddressed: 18
Too Far from Road: 15
Duplicate Addresses: 3
Coverage: 96.0%
```

### 5. Preview Results (30 seconds)

1. Still in "3. Addresses" tab
2. Click **"Preview on Map"**
3. A new layer appears showing addressed buildings
4. Buildings are color-coded:
   - 🟢 Green: Validated
   - 🟡 Yellow: Not validated
   - 🔴 Red: Issues

### 6. Save to Database (30 seconds)

1. Switch to **"5. Database"** tab
2. Click **"Save All Data"**
3. Confirmation: "All data saved to database!"
4. Click **"Refresh Statistics"** to see summary

### 7. Export (30 seconds)

1. In "5. Database" tab
2. Click **"Export GeoJSON"**
3. Choose save location: `my_addresses.geojson`
4. Done! ✓

## Example Results

Your GeoJSON will contain:

```json
{
  "type": "FeatureCollection",
  "features": [
    {
      "type": "Feature",
      "geometry": {
        "type": "Polygon",
        "coordinates": [...]
      },
      "properties": {
        "address_id": 1,
        "building_id": 42,
        "house_number": 123,
        "street_name": "Main Street",
        "postal_code": "12345",
        "full_address": "123, Main Street, 12345",
        "validated": false,
        "manually_edited": false
      }
    },
    ...
  ]
}
```

## Optional: Manual Editing

If you need to fix specific addresses:

1. Switch to **"4. Edit"** tab
2. Type address in search: "Main Street"
3. Click **"Search"**
4. Select address from table
5. Edit fields as needed
6. Click **"Save Changes"**

## Tips for Best Results

### ✓ Do's
- Use projected CRS (e.g., UTM), not WGS84
- Ensure road layer has name attribute
- Clean your data before processing
- Start with a small test area

### ✗ Don'ts
- Don't use geographic coordinates for topology
- Don't run on huge datasets without testing first
- Don't skip the topology correction step
- Don't ignore validation warnings

## Common Scenarios

### Scenario 1: Small Town (< 1000 buildings)
- Time: ~5 minutes
- Can process all at once
- Manual editing minimal

### Scenario 2: City District (1000-10,000 buildings)
- Time: ~20 minutes
- Process by neighborhoods
- Review duplicates carefully
- Some manual editing expected

### Scenario 3: Large City (> 10,000 buildings)
- Time: 1-2 hours
- Split into multiple areas
- Use batch processing (see API docs)
- Quality review by district

## Next Steps

- Read full [README.md](README.md) for detailed features
- Check [USER_GUIDE.md](USER_GUIDE.md) for advanced usage
- Explore API for automation
- Customize numbering schemes

## Getting Help

**Issue:** Low coverage percentage
**Solution:** Increase max building-road distance or check road names

**Issue:** Many duplicates
**Solution:** Check for overlapping buildings or review road names

**Issue:** Slow processing
**Solution:** Process smaller areas or upgrade hardware

**Need more help?**
- Check documentation
- Open GitHub issue
- Email: support@urbanplanning.com
