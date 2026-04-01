#!/usr/bin/env python3
"""
Phase 2a: Build coastline polygon for Ishigaki Island.

Uses M7021 海岸線 as primary source, OSM natural=coastline as secondary.
M7021 is the official hydrographic chart baseline; OSM may be more current
for areas with recent coastal construction (ports, seawalls, reclamation).

Adapted from Solomon Islands build_coastline.py.

Input:  M7021_先島諸島_海岸線.shp
        OSM coastline via Overpass API
Output: ishigaki_coastline.pkl (GeoDataFrame of land polygons)
"""

import os
import numpy as np
import geopandas as gpd
import requests
import pickle
from shapely.geometry import (
    Polygon, MultiPolygon, LineString, MultiLineString, box
)
from shapely.ops import polygonize, unary_union, linemerge
from shapely.validation import make_valid
from scipy.spatial import cKDTree

print("=" * 70)
print("Build Ishigaki Island Coastline")
print("=" * 70)
print()

# =====================================================================
# CONFIGURATION
# =====================================================================

M7021_DIR = os.path.expanduser(
    '~/documents/gis_data/M7021(Ver.2.0)/'
)
COASTLINE_SHP = os.path.join(M7021_DIR, 'M7021_先島諸島_海岸線.shp')

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'input_data')
os.makedirs(OUTPUT_DIR, exist_ok=True)
OUTPUT_PATH = os.path.join(OUTPUT_DIR, 'ishigaki_coastline.pkl')

# Domain (slightly padded for coastline continuity)
DOMAIN = {
    'lon_min': 123.95,
    'lon_max': 124.65,
    'lat_min': 24.15,
    'lat_max': 24.70,
}

# Snap tolerance for connecting line endpoints (degrees, ~50m)
SNAP_TOLERANCE = 0.0005

# Minimum polygon area (degrees², ~1000 m²)
MIN_AREA = 1e-7

print(f"Domain: lon [{DOMAIN['lon_min']}, {DOMAIN['lon_max']}], "
      f"lat [{DOMAIN['lat_min']}, {DOMAIN['lat_max']}]")
print()

# =====================================================================
# LOAD M7021 COASTLINE (PRIMARY)
# =====================================================================

print("Loading M7021 coastline (primary source)...")
m7021_coast = gpd.read_file(COASTLINE_SHP, encoding='Shift-JIS')
m7021_coast = m7021_coast.cx[
    DOMAIN['lon_min']:DOMAIN['lon_max'],
    DOMAIN['lat_min']:DOMAIN['lat_max']
]
print(f"  Features: {len(m7021_coast)}")
print(f"  Geometry types: {m7021_coast.geometry.geom_type.unique()}")
print()

# =====================================================================
# DOWNLOAD OSM COASTLINE (SECONDARY)
# =====================================================================

print("Downloading OSM coastline (secondary source)...")

overpass_url = "https://overpass-api.de/api/interpreter"
query = f"""
[out:json][timeout:60];
(
  way["natural"="coastline"]
    ({DOMAIN['lat_min']},{DOMAIN['lon_min']},{DOMAIN['lat_max']},{DOMAIN['lon_max']});
);
out body;
>;
out skel qt;
"""

try:
    response = requests.post(overpass_url, data={'data': query}, timeout=120)
    response.raise_for_status()
    osm_data = response.json()

    # Parse OSM nodes
    nodes = {}
    for elem in osm_data['elements']:
        if elem['type'] == 'node':
            nodes[elem['id']] = (elem['lon'], elem['lat'])

    # Parse OSM ways into LineStrings
    osm_lines = []
    for elem in osm_data['elements']:
        if elem['type'] == 'way':
            coords = [nodes[nid] for nid in elem['nodes'] if nid in nodes]
            if len(coords) >= 2:
                osm_lines.append(LineString(coords))

    osm_coast = gpd.GeoDataFrame(geometry=osm_lines, crs='EPSG:4326')
    print(f"  OSM coastline features: {len(osm_coast)}")
except Exception as e:
    print(f"  WARNING: OSM download failed ({e}), using M7021 only")
    osm_coast = gpd.GeoDataFrame(geometry=[], crs='EPSG:4326')

print()

# =====================================================================
# MERGE AND POLYGONIZE COASTLINES
# =====================================================================

print("Merging coastline sources and polygonizing...")

# Combine all LineStrings
all_lines = list(m7021_coast.geometry) + list(osm_coast.geometry)
all_lines = [g for g in all_lines if g is not None and not g.is_empty]
print(f"  Total line features: {len(all_lines)}")

# Snap endpoints to connect nearby lines
print(f"  Snapping endpoints (tolerance: {SNAP_TOLERANCE * 111000:.0f}m)...")


def snap_endpoints(lines, tolerance):
    """Snap nearby endpoints of LineStrings to connect them."""
    endpoints = []
    for line in lines:
        coords = list(line.coords)
        endpoints.append(coords[0])
        endpoints.append(coords[-1])

    endpoints = np.array(endpoints)
    tree = cKDTree(endpoints)

    # Find pairs within tolerance
    pairs = tree.query_pairs(tolerance)

    # Build mapping: endpoint → representative point
    parent = list(range(len(endpoints)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        a, b = find(a), find(b)
        if a != b:
            parent[b] = a

    for i, j in pairs:
        union(i, j)

    # Compute representative (centroid) for each group
    from collections import defaultdict
    groups = defaultdict(list)
    for i in range(len(endpoints)):
        groups[find(i)].append(endpoints[i])

    rep_points = {}
    for root, pts in groups.items():
        pts = np.array(pts)
        rep_points[root] = tuple(pts.mean(axis=0))

    # Rebuild lines with snapped endpoints
    snapped = []
    for idx, line in enumerate(lines):
        coords = list(line.coords)
        start_idx = idx * 2
        end_idx = idx * 2 + 1
        coords[0] = rep_points[find(start_idx)]
        coords[-1] = rep_points[find(end_idx)]
        snapped.append(LineString(coords))

    return snapped


snapped_lines = snap_endpoints(all_lines, SNAP_TOLERANCE)

# Merge connected lines
merged = linemerge(MultiLineString(snapped_lines))
if isinstance(merged, LineString):
    merged = [merged]
elif isinstance(merged, MultiLineString):
    merged = list(merged.geoms)
else:
    merged = list(merged)

print(f"  After merging: {len(merged)} line(s)")

# Polygonize
polygons = list(polygonize(merged))
print(f"  Polygonized: {len(polygons)} polygon(s)")

# Validate and filter
valid_polys = []
for poly in polygons:
    poly = make_valid(poly)
    if poly.is_empty:
        continue
    if isinstance(poly, MultiPolygon):
        for p in poly.geoms:
            if p.area >= MIN_AREA:
                valid_polys.append(p)
    elif isinstance(poly, Polygon) and poly.area >= MIN_AREA:
        valid_polys.append(poly)

print(f"  Valid polygons (area >= {MIN_AREA}): {len(valid_polys)}")

# Sort by area (largest first)
valid_polys.sort(key=lambda p: p.area, reverse=True)

for i, p in enumerate(valid_polys[:5]):
    area_km2 = p.area * (111 * np.cos(np.radians(24.4))) * 111
    print(f"    Polygon {i}: {area_km2:.2f} km²")

print()

# =====================================================================
# CREATE OUTPUT GEODATAFRAME
# =====================================================================

print("Creating output GeoDataFrame...")

gdf = gpd.GeoDataFrame(
    {'area_km2': [p.area * (111 * np.cos(np.radians(24.4))) * 111
                  for p in valid_polys]},
    geometry=valid_polys,
    crs='EPSG:4326',
)

print(f"  Total land polygons: {len(gdf)}")
print(f"  Total land area: {gdf['area_km2'].sum():.2f} km²")
print(f"  Ishigaki Island area (reference): ~222 km²")
print()

# =====================================================================
# SAVE
# =====================================================================

print("Saving coastline...")
with open(OUTPUT_PATH, 'wb') as f:
    pickle.dump(gdf, f)
print(f"  Saved to: {OUTPUT_PATH}")

# Also save as GeoPackage for GIS viewing
gpkg_path = os.path.join(OUTPUT_DIR, 'ishigaki_coastline.gpkg')
gdf.to_file(gpkg_path, driver='GPKG')
print(f"  GeoPackage: {gpkg_path}")
print()

# =====================================================================
# VISUALIZATION
# =====================================================================

print("Creating visualization...")
import matplotlib.pyplot as plt

fig, axes = plt.subplots(1, 2, figsize=(14, 6))

ax = axes[0]
gdf.plot(ax=ax, color='tan', edgecolor='black', linewidth=0.5)
ax.set_title(f'Ishigaki Coastline ({len(gdf)} polygons)')
ax.set_xlabel('Longitude')
ax.set_ylabel('Latitude')
ax.set_aspect('equal')

ax = axes[1]
m7021_coast.plot(ax=ax, color='blue', linewidth=0.5, label='M7021')
if len(osm_coast) > 0:
    osm_coast.plot(ax=ax, color='red', linewidth=0.5, label='OSM')
ax.set_title('Coastline Sources (Blue=M7021, Red=OSM)')
ax.set_xlabel('Longitude')
ax.set_ylabel('Latitude')
ax.set_aspect('equal')
ax.legend()

plt.tight_layout()
fig_path = os.path.join(OUTPUT_DIR, 'ishigaki_coastline.png')
plt.savefig(fig_path, dpi=200)
print(f"  Figure saved to: {fig_path}")

print()
print("=" * 70)
print("COASTLINE BUILD COMPLETE")
print("=" * 70)
