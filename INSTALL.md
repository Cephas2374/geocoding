# Installation Guide

## Prerequisites

1. **QGIS 3.0 or higher**
   - Download from: https://qgis.org/en/site/forusers/download.html

2. **Python 3.7+**
   - Usually comes with QGIS
   - Check version: Open QGIS Python Console and type: `import sys; print(sys.version)`

## Step-by-Step Installation

### Windows

1. **Install Python dependencies:**
   
   Open OSGeo4W Shell (comes with QGIS):
   ```bash
   cd "d:\urban_planning"
   python-qgis -m pip install -r requirements.txt
   ```

2. **Copy plugin to QGIS:**
   ```bash
   xcopy /E /I "d:\urban_planning" "%APPDATA%\QGIS\QGIS3\profiles\default\python\plugins\urban_planning"
   ```

3. **Enable plugin:**
   - Open QGIS
   - Go to `Plugins` → `Manage and Install Plugins`
   - Click on `Installed` tab
   - Find "Urban Address Manager"
   - Check the box to enable it

### Linux

1. **Install dependencies:**
   ```bash
   cd /path/to/urban_planning
   pip3 install -r requirements.txt
   ```

2. **Copy plugin:**
   ```bash
   mkdir -p ~/.local/share/QGIS/QGIS3/profiles/default/python/plugins
   cp -r urban_planning ~/.local/share/QGIS/QGIS3/profiles/default/python/plugins/
   ```

3. **Enable plugin in QGIS** (same as Windows)

### macOS

1. **Install dependencies:**
   ```bash
   cd /path/to/urban_planning
   pip3 install -r requirements.txt
   ```

2. **Copy plugin:**
   ```bash
   mkdir -p ~/Library/Application\ Support/QGIS/QGIS3/profiles/default/python/plugins
   cp -r urban_planning ~/Library/Application\ Support/QGIS/QGIS3/profiles/default/python/plugins/
   ```

3. **Enable plugin in QGIS** (same as Windows)

## Verify Installation

1. Open QGIS
2. You should see a new toolbar button with the Urban Address Manager icon
3. Click it or go to `Vector` → `Urban Address Manager`
4. The plugin dialog should open

## Troubleshooting

### Missing Dependencies

If you get import errors, install packages individually:

```bash
python-qgis -m pip install geopandas
python-qgis -m pip install shapely
python-qgis -m pip install networkx
python-qgis -m pip install rasterio
python-qgis -m pip install sqlalchemy
python-qgis -m pip install osmnx
```

### Plugin Not Showing

1. Check QGIS plugin folder exists
2. Ensure folder is named exactly `urban_planning`
3. Restart QGIS
4. Check Python Console for errors: `Plugins` → `Python Console`

### Permission Errors

On Linux/macOS, you may need:
```bash
chmod -R 755 ~/.local/share/QGIS/QGIS3/profiles/default/python/plugins/urban_planning
```

## Docker Installation (Advanced)

If you want to run this in a Docker container:

```dockerfile
FROM qgis/qgis:latest

COPY requirements.txt /tmp/
RUN pip3 install -r /tmp/requirements.txt

COPY . /root/.local/share/QGIS/QGIS3/profiles/default/python/plugins/urban_planning/

CMD ["qgis"]
```

Build and run:
```bash
docker build -t qgis-urban-planning .
docker run -it qgis-urban-planning
```
