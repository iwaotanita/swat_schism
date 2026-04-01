#!/usr/bin/env python3
"""
Phase 2b: Download reef, mangrove, and stream features from OSM.

Queries Overpass API for:
  - natural=reef (coral reef polygons)
  - natural=mangrove (mangrove forest polygons)
  - waterway=river/stream (stream mouths for point source injection)

Adapted from Solomon Islands download_reef_osm.py.

Output:
  ishigaki_reef.pkl       — reef polygons (GeoDataFrame)
  ishigaki_mangrove.pkl   — mangrove polygons (GeoDataFrame)
  ishigaki_stream_mouths.pkl — stream/river mouth points (GeoDataFrame)
"""

import os
import numpy as np
import geopandas as gpd
import requests
import pickle
from shapely.geometry import (
    Point, Polygon, MultiPolygon, LineString, MultiLineString
)
from shapely.validation import make_valid

print("=" * 70)
print("Download OSM Features for Ishigaki Island")
print("=" * 70)
print()

# =====================================================================
# CONFIGURATION
# =====================================================================

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'input_data')
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Domain
DOMAIN = {
    'lat_min': 24.15,
    'lat_max': 24.70,
    'lon_min': 123.95,
    'lon_max': 124.65,
}

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
OVERPASS_TIMEOUT = 120

# Minimum polygon area (degrees²)
MIN_AREA = 1e-9

print(f"Domain: lon [{DOMAIN['lon_min']}, {DOMAIN['lon_max']}], "
      f"lat [{DOMAIN['lat_min']}, {DOMAIN['lat_max']}]")
print()


# =====================================================================
# HELPER FUNCTIONS
# =====================================================================

def overpass_query(query_body):
    """Execute an Overpass API query and return parsed JSON."""
    query = f"[out:json][timeout:{OVERPASS_TIMEOUT}];\n{query_body}\nout body;\n>;\nout skel qt;"
    response = requests.post(OVERPASS_URL, data={'data': query}, timeout=OVERPASS_TIMEOUT + 30)
    response.raise_for_status()
    return response.json()


def parse_nodes(data):
    """Extract node coordinates from Overpass response."""
    nodes = {}
    for elem in data['elements']:
        if elem['type'] == 'node':
            nodes[elem['id']] = (elem['lon'], elem['lat'])
    return nodes


def ways_to_polygons(data, nodes):
    """Convert OSM ways to Shapely Polygons."""
    polygons = []
    for elem in data['elements']:
        if elem['type'] != 'way':
            continue
        coords = [nodes[nid] for nid in elem['nodes'] if nid in nodes]
        if len(coords) < 3:
            continue
        # Close the ring if needed
        if coords[0] != coords[-1]:
            coords.append(coords[0])
        try:
            poly = Polygon(coords)
            poly = make_valid(poly)
            if not poly.is_empty and poly.area >= MIN_AREA:
                if isinstance(poly, MultiPolygon):
                    polygons.extend(p for p in poly.geoms if p.area >= MIN_AREA)
                elif isinstance(poly, Polygon):
                    polygons.append(poly)
        except Exception:
            pass
    return polygons


def ways_to_lines(data, nodes):
    """Convert OSM ways to Shapely LineStrings."""
    lines = []
    tags_list = []
    for elem in data['elements']:
        if elem['type'] != 'way':
            continue
        coords = [nodes[nid] for nid in elem['nodes'] if nid in nodes]
        if len(coords) < 2:
            continue
        lines.append(LineString(coords))
        tags_list.append(elem.get('tags', {}))
    return lines, tags_list


# =====================================================================
# DOWNLOAD REEF DATA
# =====================================================================

print("Downloading reef polygons (natural=reef)...")
bbox = f"{DOMAIN['lat_min']},{DOMAIN['lon_min']},{DOMAIN['lat_max']},{DOMAIN['lon_max']}"

try:
    reef_data = overpass_query(f'(way["natural"="reef"]({bbox}););')
    reef_nodes = parse_nodes(reef_data)
    reef_polys = ways_to_polygons(reef_data, reef_nodes)

    reef_gdf = gpd.GeoDataFrame(geometry=reef_polys, crs='EPSG:4326')
    reef_gdf['area_km2'] = reef_gdf.geometry.area * (111 * np.cos(np.radians(24.4))) * 111

    print(f"  Reef polygons: {len(reef_gdf)}")
    print(f"  Total reef area: {reef_gdf['area_km2'].sum():.2f} km²")

    with open(os.path.join(OUTPUT_DIR, 'ishigaki_reef.pkl'), 'wb') as f:
        pickle.dump(reef_gdf, f)
    reef_gdf.to_file(os.path.join(OUTPUT_DIR, 'ishigaki_reef.gpkg'), driver='GPKG')

except Exception as e:
    print(f"  WARNING: Reef download failed ({e})")
    reef_gdf = gpd.GeoDataFrame(geometry=[], crs='EPSG:4326')

print()

# =====================================================================
# DOWNLOAD MANGROVE DATA
# =====================================================================

print("Downloading mangrove polygons (natural=mangrove)...")

try:
    mangrove_data = overpass_query(f'(way["natural"="mangrove"]({bbox}););')
    mangrove_nodes = parse_nodes(mangrove_data)
    mangrove_polys = ways_to_polygons(mangrove_data, mangrove_nodes)

    mangrove_gdf = gpd.GeoDataFrame(geometry=mangrove_polys, crs='EPSG:4326')
    mangrove_gdf['area_km2'] = mangrove_gdf.geometry.area * (111 * np.cos(np.radians(24.4))) * 111

    print(f"  Mangrove polygons: {len(mangrove_gdf)}")
    print(f"  Total mangrove area: {mangrove_gdf['area_km2'].sum():.4f} km²")
    if len(mangrove_gdf) > 0:
        for i, row in mangrove_gdf.iterrows():
            centroid = row.geometry.centroid
            print(f"    Polygon {i}: {row['area_km2']:.4f} km² "
                  f"at ({centroid.x:.4f}, {centroid.y:.4f})")

    with open(os.path.join(OUTPUT_DIR, 'ishigaki_mangrove.pkl'), 'wb') as f:
        pickle.dump(mangrove_gdf, f)
    if len(mangrove_gdf) > 0:
        mangrove_gdf.to_file(os.path.join(OUTPUT_DIR, 'ishigaki_mangrove.gpkg'), driver='GPKG')

except Exception as e:
    print(f"  WARNING: Mangrove download failed ({e})")
    mangrove_gdf = gpd.GeoDataFrame(geometry=[], crs='EPSG:4326')

print()

# =====================================================================
# DOWNLOAD WATERWAY DATA (STREAMS AND RIVERS)
# =====================================================================

print("Downloading waterways (river/stream mouths)...")

try:
    waterway_data = overpass_query(
        f'(way["waterway"~"river|stream|canal|drain"]({bbox}););'
    )
    waterway_nodes = parse_nodes(waterway_data)
    waterway_lines, waterway_tags = ways_to_lines(waterway_data, waterway_nodes)

    print(f"  Waterway features: {len(waterway_lines)}")

    # Extract stream mouth points (terminal point of each waterway,
    # assumed to be the downstream end = last coordinate)
    mouths = []
    names = []
    waterway_types = []
    for line, tags in zip(waterway_lines, waterway_tags):
        coords = list(line.coords)
        # The last point is typically the downstream end (mouth)
        mouth_point = Point(coords[-1])
        mouths.append(mouth_point)
        names.append(tags.get('name', tags.get('name:en', '')))
        waterway_types.append(tags.get('waterway', 'unknown'))

    mouths_gdf = gpd.GeoDataFrame(
        {'name': names, 'waterway_type': waterway_types},
        geometry=mouths,
        crs='EPSG:4326',
    )

    # Also save the full waterway lines for reference
    lines_gdf = gpd.GeoDataFrame(
        {'name': names, 'waterway_type': waterway_types},
        geometry=waterway_lines,
        crs='EPSG:4326',
    )

    print(f"  Stream/river mouths: {len(mouths_gdf)}")
    named = mouths_gdf[mouths_gdf['name'] != '']
    if len(named) > 0:
        print(f"  Named waterways:")
        for _, row in named.iterrows():
            print(f"    {row['name']} ({row['waterway_type']}) "
                  f"at ({row.geometry.x:.4f}, {row.geometry.y:.4f})")

    with open(os.path.join(OUTPUT_DIR, 'ishigaki_stream_mouths.pkl'), 'wb') as f:
        pickle.dump(mouths_gdf, f)
    with open(os.path.join(OUTPUT_DIR, 'ishigaki_waterways.pkl'), 'wb') as f:
        pickle.dump(lines_gdf, f)
    mouths_gdf.to_file(os.path.join(OUTPUT_DIR, 'ishigaki_stream_mouths.gpkg'), driver='GPKG')
    lines_gdf.to_file(os.path.join(OUTPUT_DIR, 'ishigaki_waterways.gpkg'), driver='GPKG')

except Exception as e:
    print(f"  WARNING: Waterway download failed ({e})")
    mouths_gdf = gpd.GeoDataFrame(geometry=[], crs='EPSG:4326')
    lines_gdf = gpd.GeoDataFrame(geometry=[], crs='EPSG:4326')

print()

# =====================================================================
# VISUALIZATION
# =====================================================================

print("Creating visualization...")
import matplotlib.pyplot as plt

fig, ax = plt.subplots(1, 1, figsize=(10, 8))

# Plot reef
if len(reef_gdf) > 0:
    reef_gdf.plot(ax=ax, color='coral', alpha=0.5, edgecolor='red',
                  linewidth=0.5, label=f'Reef ({len(reef_gdf)})')

# Plot mangrove
if len(mangrove_gdf) > 0:
    mangrove_gdf.plot(ax=ax, color='darkgreen', alpha=0.5, edgecolor='green',
                      linewidth=0.5, label=f'Mangrove ({len(mangrove_gdf)})')

# Plot waterways
if len(lines_gdf) > 0:
    lines_gdf.plot(ax=ax, color='blue', linewidth=0.5,
                   label=f'Waterways ({len(lines_gdf)})')

# Plot stream mouths
if len(mouths_gdf) > 0:
    mouths_gdf.plot(ax=ax, color='red', markersize=10, marker='o',
                    label=f'Stream mouths ({len(mouths_gdf)})')

ax.set_xlim(DOMAIN['lon_min'], DOMAIN['lon_max'])
ax.set_ylim(DOMAIN['lat_min'], DOMAIN['lat_max'])
ax.set_title('Ishigaki OSM Features')
ax.set_xlabel('Longitude')
ax.set_ylabel('Latitude')
ax.set_aspect('equal')
ax.legend(loc='upper left')

plt.tight_layout()
fig_path = os.path.join(OUTPUT_DIR, 'ishigaki_osm_features.png')
plt.savefig(fig_path, dpi=200)
print(f"  Figure saved to: {fig_path}")

print()
print("=" * 70)
print("OSM FEATURE DOWNLOAD COMPLETE")
print("=" * 70)
print()
print("Summary of outputs:")
print(f"  Reef polygons:    {os.path.join(OUTPUT_DIR, 'ishigaki_reef.pkl')}")
print(f"  Mangrove polygons: {os.path.join(OUTPUT_DIR, 'ishigaki_mangrove.pkl')}")
print(f"  Stream mouths:    {os.path.join(OUTPUT_DIR, 'ishigaki_stream_mouths.pkl')}")
print(f"  Waterway lines:   {os.path.join(OUTPUT_DIR, 'ishigaki_waterways.pkl')}")
