#!/usr/bin/env python3
"""
Phase 2a: Build robust coastline polygons for Ishigaki Island using OSM.

Updated to incorporate man-made coastal structures:
- barrier=breakwater (防波堤)
- man_made=breakwater
- man_made=pier
- man_made=groyne (突堤)

These features are buffered by 5m to create solid land barriers.
"""

import os
import numpy as np
import geopandas as gpd
import requests
import pickle
import time
from shapely.geometry import (
    Polygon, MultiPolygon, LineString, MultiLineString, box
)
from shapely.ops import polygonize, unary_union, linemerge
from shapely.validation import make_valid

print("=" * 70)
print("Build Ishigaki Island Coastline (OSM Primary + Man-made Structures)")
print("=" * 70)

# =====================================================================
# CONFIGURATION
# =====================================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
M7021_DIR = os.path.expanduser('~/documents/gis_data/M7021(Ver.2.0)/')
COASTLINE_SHP = os.path.join(M7021_DIR, 'M7021_先島諸島_海岸線.shp')
OUTPUT_DIR = os.path.join(BASE_DIR, 'input_data')
os.makedirs(OUTPUT_DIR, exist_ok=True)
OUTPUT_PATH = os.path.join(OUTPUT_DIR, 'ishigaki_coastline.pkl')

# Slightly wider domain for coastline continuity
DOMAIN = {
    'lon_min': 123.85, 'lon_max': 124.75,
    'lat_min': 24.10, 'lat_max': 24.85,
}

# =====================================================================
# 1. DOWNLOAD FROM OSM
# =====================================================================
print("Downloading OSM coastline and coastal structures...")

def get_osm_data(bbox):
    overpass_url = "https://overpass-api.de/api/interpreter"
    
    # Query for coastline AND man-made structures
    query = f"""
    [out:json][timeout:180];
    (
      way["natural"="coastline"]({bbox['lat_min']},{bbox['lon_min']},{bbox['lat_max']},{bbox['lon_max']});
      way["barrier"="breakwater"]({bbox['lat_min']},{bbox['lon_min']},{bbox['lat_max']},{bbox['lon_max']});
      way["man_made"="breakwater"]({bbox['lat_min']},{bbox['lon_min']},{bbox['lat_max']},{bbox['lon_max']});
      way["man_made"="pier"]({bbox['lat_min']},{bbox['lon_min']},{bbox['lat_max']},{bbox['lon_max']});
      way["man_made"="groyne"]({bbox['lat_min']},{bbox['lon_min']},{bbox['lat_max']},{bbox['lon_max']});
    );
    out body;
    >;
    out skel qt;
    """
    
    try:
        response = requests.post(overpass_url, data={'data': query}, timeout=180)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        print(f"    Failed: {e}")
        return None

osm_data = get_osm_data(DOMAIN)
osm_polys = []

if osm_data:
    nodes = {node['id']: (node['lon'], node['lat']) for node in osm_data['elements'] if node['type'] == 'node'}
    
    coast_ways = []
    structure_ways = []
    
    for elem in osm_data['elements']:
        if elem['type'] == 'way':
            coords = [nodes[nid] for nid in elem['nodes'] if nid in nodes]
            if len(coords) < 2: continue
            
            line = LineString(coords)
            tags = elem.get('tags', {})
            
            # Coastlines are used to form main land polygons
            if tags.get('natural') == 'coastline':
                coast_ways.append(line)
            else:
                # Structures are buffered to create land "ribbons"
                # 0.00005 deg is approx 5 meters
                structure_ways.append(line.buffer(0.00005))
    
    # Polygonize OSM coast ways
    osm_polys = list(polygonize(coast_ways))
    # Add buffered structures
    osm_polys.extend(structure_ways)
    print(f"  Extracted {len(osm_polys)} polygons (incl. man-made structures) from OSM")
else:
    print("  WARNING: OSM download failed.")

# =====================================================================
# 2. LOAD M7021 FALLBACK (IF OSM FAILED OR IS INCOMPLETE)
# =====================================================================
m7021_polys = []
current_area = sum(p.area for p in osm_polys) * (111**2) * np.cos(np.radians(24.4))

if current_area < 200:
    print(f"  OSM area ({current_area:.1f} km2) seems low. Merging with M7021...")
    if os.path.exists(COASTLINE_SHP):
        m7021_gdf = gpd.read_file(COASTLINE_SHP, encoding='Shift-JIS')
        m7021_gdf = m7021_gdf.cx[DOMAIN['lon_min']:DOMAIN['lon_max'], DOMAIN['lat_min']:DOMAIN['lat_max']]
        merged_m7021 = unary_union(m7021_gdf.geometry).buffer(0.0001).buffer(-0.0001)
        if isinstance(merged_m7021, Polygon):
            m7021_polys = [merged_m7021]
        elif isinstance(merged_m7021, MultiPolygon):
            m7021_polys = list(merged_m7021.geoms)
        print(f"  Added {len(m7021_polys)} M7021 polygons")

# =====================================================================
# 3. CONSOLIDATE AND FILTER
# =====================================================================
all_polys = osm_polys + m7021_polys
# Use a very small buffer to merge touching structures with the coast
merged_land = unary_union([p for p in all_polys if not p.is_empty]).buffer(0.00001).buffer(-0.00001)

if isinstance(merged_land, Polygon):
    final_polys = [merged_land]
else:
    final_polys = list(merged_land.geoms)

valid_polys = []
for p in final_polys:
    p = make_valid(p)
    area_km2 = p.area * (111 * np.cos(np.radians(24.4))) * 111
    if area_km2 > 0.001: # Lower threshold to keep small breakwaters
        valid_polys.append(p)

valid_polys.sort(key=lambda p: p.area, reverse=True)

print(f"\nFinal Land Summary:")
for i, p in enumerate(valid_polys[:10]):
    area_km2 = p.area * (111 * np.cos(np.radians(24.4))) * 111
    print(f"  Polygon {i:2d}: {area_km2:6.4f} km2")

# =====================================================================
# 4. SAVE
# =====================================================================
gdf = gpd.GeoDataFrame(
    {'area_km2': [p.area * (111 * np.cos(np.radians(24.4))) * 111 for p in valid_polys]},
    geometry=valid_polys, crs='EPSG:4326'
)

total_area = gdf['area_km2'].sum()
print(f"\nTotal land area: {total_area:.2f} km2 (Ishigaki target ~222 km2)")

with open(OUTPUT_PATH, 'wb') as f:
    pickle.dump(gdf, f)
print(f"Saved to: {OUTPUT_PATH}")

# Save as GPKG for check
gdf.to_file(os.path.join(OUTPUT_DIR, 'ishigaki_coastline_structures.gpkg'), driver='GPKG')
print("=" * 70)
