#!/usr/bin/env python3
"""
Phase 1: Extract bathymetry point cloud from M7021 contour shapefiles.

Samples points along M7021 depth contour lines and coastline, saves as
a point cloud (lon, lat, depth). Depth is assigned to mesh nodes directly
by the mesh generator using griddata interpolation — no intermediate
raster grid is needed.

Input:  M7021_先島諸島_等深線.shp  (depth contours, Shift-JIS)
        M7021_先島諸島_海岸線.shp  (coastline, depth=0)
Output: ishigaki_bathymetry_points.pkl  (dict with 'lon', 'lat', 'depth' arrays)
"""

import os
import numpy as np
import geopandas as gpd
import pickle
import matplotlib.pyplot as plt

print("=" * 70)
print("Extract M7021 Bathymetry Point Cloud for Ishigaki Island")
print("=" * 70)
print()

# =====================================================================
# CONFIGURATION
# =====================================================================

M7021_DIR = os.path.expanduser(
    '~/documents/gis_data/M7021(Ver.2.0)/'
)
CONTOUR_SHP = os.path.join(M7021_DIR, 'M7021_先島諸島_等深線.shp')
COASTLINE_SHP = os.path.join(M7021_DIR, 'M7021_先島諸島_海岸線.shp')
LOWTIDE_SHP = os.path.join(M7021_DIR, 'M7021_先島諸島_低潮線.shp')

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'input_data')
os.makedirs(OUTPUT_DIR, exist_ok=True)
OUTPUT_PATH = os.path.join(OUTPUT_DIR, 'ishigaki_bathymetry_points.pkl')
LOWTIDE_OUTPUT = os.path.join(OUTPUT_DIR, 'ishigaki_lowtide_line.pkl')

# Ishigaki domain (lon/lat, WGS84)
# Ishigaki land (~124.05–124.35, ~24.30–24.62) + ~10km offshore buffer
# for open boundary forcing (GLORYS/tidal)
DOMAIN = {
    'lon_min': 123.96,
    'lon_max': 124.44,
    'lat_min': 24.21,
    'lat_max': 24.71,
}

# Sampling interval along contour lines (meters, approximate)
SAMPLE_INTERVAL_M = 10.0
DEG_PER_M = 1.0 / 111000.0
SAMPLE_INTERVAL_DEG = SAMPLE_INTERVAL_M * DEG_PER_M

print(f"Domain: lon [{DOMAIN['lon_min']}, {DOMAIN['lon_max']}], "
      f"lat [{DOMAIN['lat_min']}, {DOMAIN['lat_max']}]")
print(f"Contour sampling interval: {SAMPLE_INTERVAL_M:.0f} m")
print()

# =====================================================================
# LOAD AND CLIP DATA
# =====================================================================

print("Loading M7021 depth contours...")
contours = gpd.read_file(CONTOUR_SHP, encoding='Shift-JIS')
print(f"  Total contours (all Sakishima): {len(contours)}")

contours_ishi = contours.cx[
    DOMAIN['lon_min']:DOMAIN['lon_max'],
    DOMAIN['lat_min']:DOMAIN['lat_max']
]
print(f"  Ishigaki domain contours: {len(contours_ishi)}")
print(f"  Depth range: {contours_ishi['鉛直値'].min():.0f} – "
      f"{contours_ishi['鉛直値'].max():.0f} m")
print()

print("Loading M7021 coastline...")
coastline = gpd.read_file(COASTLINE_SHP, encoding='Shift-JIS')
coastline_ishi = coastline.cx[
    DOMAIN['lon_min']:DOMAIN['lon_max'],
    DOMAIN['lat_min']:DOMAIN['lat_max']
]
print(f"  Ishigaki coastline features: {len(coastline_ishi)}")
print()

print("Loading M7021 low-tide line (低潮線)...")
lowtide = gpd.read_file(LOWTIDE_SHP, encoding='Shift-JIS')
lowtide_ishi = lowtide.cx[
    DOMAIN['lon_min']:DOMAIN['lon_max'],
    DOMAIN['lat_min']:DOMAIN['lat_max']
]
print(f"  Ishigaki 低潮線 features: {len(lowtide_ishi)}")
print()

# =====================================================================
# SAMPLE POINTS ALONG CONTOUR LINES
# =====================================================================

print("Sampling points along contour lines...")


def sample_line(geom, interval_deg):
    """Sample points at regular intervals along a LineString."""
    if geom is None or geom.is_empty:
        return np.array([]).reshape(0, 2)
    length = geom.length
    if length == 0:
        return np.array([]).reshape(0, 2)
    n_points = max(2, int(length / interval_deg) + 1)
    fractions = np.linspace(0, 1, n_points)
    coords = np.array([geom.interpolate(f, normalized=True).coords[0]
                        for f in fractions])
    return coords[:, :2]  # lon, lat


# Sample depth contour points (positive depth = ocean, SCHISM convention)
all_lon = []
all_lat = []
all_depth = []

for _, row in contours_ishi.iterrows():
    depth = row['鉛直値']  # positive value from M7021
    coords = sample_line(row.geometry, SAMPLE_INTERVAL_DEG)
    if len(coords) > 0:
        all_lon.append(coords[:, 0])
        all_lat.append(coords[:, 1])
        all_depth.append(np.full(len(coords), depth))  # positive = ocean depth

# Sample coastline points (depth = 0)
for _, row in coastline_ishi.iterrows():
    coords = sample_line(row.geometry, SAMPLE_INTERVAL_DEG)
    if len(coords) > 0:
        all_lon.append(coords[:, 0])
        all_lat.append(coords[:, 1])
        all_depth.append(np.zeros(len(coords)))

lon = np.concatenate(all_lon)
lat = np.concatenate(all_lat)
depth = np.concatenate(all_depth)

print(f"  Total sampled points: {len(lon):,}")
print(f"  Depth range: {depth.min():.1f} – {depth.max():.1f} m (SCHISM positive)")
print()

# =====================================================================
# SAVE POINT CLOUD
# =====================================================================

print("Saving bathymetry point cloud...")

output_data = {
    'lon': lon,
    'lat': lat,
    'depth': depth,    # positive = ocean depth (SCHISM convention)
    'domain': DOMAIN,
    'sample_interval_m': SAMPLE_INTERVAL_M,
    'source': 'M7021 Ver.2.0',
}

with open(OUTPUT_PATH, 'wb') as f:
    pickle.dump(output_data, f)

file_size_mb = os.path.getsize(OUTPUT_PATH) / 1e6
print(f"  Saved to: {OUTPUT_PATH}")
print(f"  File size: {file_size_mb:.1f} MB")
print()

# Save 低潮線 (low-tide line) as GeoDataFrame pickle for mesh refinement
print("Saving 低潮線 (low-tide line) for mesh refinement...")
lowtide_ishi_clean = lowtide_ishi[~lowtide_ishi.geometry.is_empty].copy()
lowtide_ishi_clean.crs = 'EPSG:4326'
with open(LOWTIDE_OUTPUT, 'wb') as f:
    pickle.dump(lowtide_ishi_clean, f)
lowtide_ishi_clean.to_file(
    os.path.join(OUTPUT_DIR, 'ishigaki_lowtide_line.gpkg'), driver='GPKG')
print(f"  Saved: {LOWTIDE_OUTPUT} ({len(lowtide_ishi_clean)} lines)")
print()

# =====================================================================
# VISUALIZATION
# =====================================================================

print("Creating visualization...")

fig, axes = plt.subplots(1, 2, figsize=(14, 6))

# Plot 1: All points colored by depth
ax = axes[0]
sc = ax.scatter(lon, lat, c=depth, s=0.1, cmap='viridis', vmin=0, vmax=200)
ax.set_title(f'Bathymetry Point Cloud (n={len(lon):,})')
ax.set_xlabel('Longitude')
ax.set_ylabel('Latitude')
ax.set_aspect('equal')
plt.colorbar(sc, ax=ax, label='Depth (m)')

# Plot 2: Shallow detail (0-50m)
shallow = depth <= 50
ax = axes[1]
sc = ax.scatter(lon[shallow], lat[shallow], c=depth[shallow],
                s=0.5, cmap='viridis', vmin=0, vmax=50)
ax.set_title(f'Shallow Points ≤50m (n={np.sum(shallow):,})')
ax.set_xlabel('Longitude')
ax.set_ylabel('Latitude')
ax.set_aspect('equal')
plt.colorbar(sc, ax=ax, label='Depth (m)')

plt.tight_layout()
fig_path = os.path.join(OUTPUT_DIR, 'ishigaki_bathymetry_points.png')
plt.savefig(fig_path, dpi=200)
print(f"  Figure saved to: {fig_path}")
print()

print("=" * 70)
print("BATHYMETRY POINT CLOUD EXTRACTION COMPLETE")
print("=" * 70)
print()
print("This point cloud will be used by the mesh generator to assign")
print("depth to mesh nodes via griddata interpolation (no raster grid needed).")
