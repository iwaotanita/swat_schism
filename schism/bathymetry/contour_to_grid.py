#!/usr/bin/env python3
"""
Phase 1a: Convert M7021 bathymetry contours to gridded depth data.

Reads Japanese hydrographic chart (M7021 Ver.2.0) contour shapefiles,
samples points along contour lines, adds coastline (depth=0), and
interpolates to a regular grid using scipy.interpolate.griddata.

Input:  M7021_先島諸島_等深線.shp  (depth contours, Shift-JIS)
        M7021_先島諸島_海岸線.shp  (coastline, depth=0)
Output: ishigaki_bathymetry_grid.pkl
"""

import os
import numpy as np
import geopandas as gpd
import pickle
from shapely.geometry import LineString
import matplotlib.pyplot as plt

print("=" * 70)
print("M7021 Contour → Gridded Bathymetry for Ishigaki Island")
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

OUTPUT_DIR = os.path.dirname(os.path.abspath(__file__))
INPUT_DATA_DIR = os.path.join(OUTPUT_DIR, 'input_data')
os.makedirs(INPUT_DATA_DIR, exist_ok=True)
OUTPUT_PATH = os.path.join(INPUT_DATA_DIR, 'ishigaki_bathymetry_grid.pkl')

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
# Approximate degrees per meter at this latitude
DEG_PER_M = 1.0 / 111000.0
SAMPLE_INTERVAL_DEG = SAMPLE_INTERVAL_M * DEG_PER_M

# Output grid resolution (meters)
# Gmsh interpolates bathymetry onto mesh nodes, so the grid doesn't need
# to match mesh resolution — just needs to be fine enough to capture
# bathymetric features. 20m captures the M7021 contour spacing (1-10m intervals).
GRID_RESOLUTION_M = 20.0
GRID_RESOLUTION_DEG = GRID_RESOLUTION_M * DEG_PER_M

# Interpolation method
INTERP_METHOD = 'linear'

print(f"Domain: lon [{DOMAIN['lon_min']}, {DOMAIN['lon_max']}], "
      f"lat [{DOMAIN['lat_min']}, {DOMAIN['lat_max']}]")
print(f"Contour sampling interval: {SAMPLE_INTERVAL_M:.0f} m")
print(f"Output grid resolution: {GRID_RESOLUTION_M:.0f} m")
print()

# =====================================================================
# LOAD AND CLIP CONTOUR DATA
# =====================================================================

print("Loading M7021 depth contours...")
contours = gpd.read_file(CONTOUR_SHP, encoding='Shift-JIS')
print(f"  Total contours: {len(contours)}")

# Clip to Ishigaki domain
contours_ishi = contours.cx[
    DOMAIN['lon_min']:DOMAIN['lon_max'],
    DOMAIN['lat_min']:DOMAIN['lat_max']
]
print(f"  Ishigaki domain contours: {len(contours_ishi)}")
print(f"  Depth range: {contours_ishi['鉛直値'].min():.0f} – "
      f"{contours_ishi['鉛直値'].max():.0f} m")
print()

# =====================================================================
# LOAD AND CLIP COASTLINE DATA
# =====================================================================

print("Loading M7021 coastline...")
coastline = gpd.read_file(COASTLINE_SHP, encoding='Shift-JIS')
coastline_ishi = coastline.cx[
    DOMAIN['lon_min']:DOMAIN['lon_max'],
    DOMAIN['lat_min']:DOMAIN['lat_max']
]
print(f"  Ishigaki coastline features: {len(coastline_ishi)}")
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


# Sample contour points
all_points = []
for _, row in contours_ishi.iterrows():
    depth = row['鉛直値']
    coords = sample_line(row.geometry, SAMPLE_INTERVAL_DEG)
    if len(coords) > 0:
        depths = np.full(len(coords), -depth)  # negative = ocean for interpolation
        all_points.append(np.column_stack([coords, depths]))

# Sample coastline points (depth = 0)
for _, row in coastline_ishi.iterrows():
    coords = sample_line(row.geometry, SAMPLE_INTERVAL_DEG)
    if len(coords) > 0:
        depths = np.zeros(len(coords))
        all_points.append(np.column_stack([coords, depths]))

all_points = np.vstack(all_points)
print(f"  Total sampled points: {len(all_points):,}")
print(f"  Depth range: {all_points[:, 2].min():.1f} to {all_points[:, 2].max():.1f} m")
print()

# =====================================================================
# INTERPOLATE TO REGULAR GRID
# =====================================================================

print(f"Interpolating to {GRID_RESOLUTION_M:.0f}m regular grid ({INTERP_METHOD})...")

grid_lon = np.arange(DOMAIN['lon_min'], DOMAIN['lon_max'], GRID_RESOLUTION_DEG)
grid_lat = np.arange(DOMAIN['lat_min'], DOMAIN['lat_max'], GRID_RESOLUTION_DEG)
grid_lon_2d, grid_lat_2d = np.meshgrid(grid_lon, grid_lat)

print(f"  Grid shape: {grid_lon_2d.shape}")
print(f"  Grid points: {grid_lon_2d.size:,}")

# Subsample source points if too many (Delaunay triangulation of >2M points
# can cause OOM). Keep every Nth point to stay under ~2M.
MAX_POINTS = 2_000_000
if len(all_points) > MAX_POINTS:
    step = len(all_points) // MAX_POINTS + 1
    print(f"  Subsampling source points: {len(all_points):,} → {len(all_points)//step:,} (step={step})")
    all_points = all_points[::step]

from scipy.interpolate import LinearNDInterpolator

print("  Building Delaunay triangulation from source points...")
interpolator = LinearNDInterpolator(all_points[:, :2], all_points[:, 2])

print("  Evaluating on grid (chunked)...")
depth_grid = np.full(grid_lon_2d.shape, np.nan)
CHUNK_ROWS = 200
n_rows = grid_lon_2d.shape[0]
for i in range(0, n_rows, CHUNK_ROWS):
    end = min(i + CHUNK_ROWS, n_rows)
    chunk_lon = grid_lon_2d[i:end]
    chunk_lat = grid_lat_2d[i:end]
    coords = np.column_stack([chunk_lon.ravel(), chunk_lat.ravel()])
    depth_grid[i:end] = interpolator(coords).reshape(chunk_lon.shape)
    if (i // CHUNK_ROWS) % 10 == 0:
        print(f"    Row {i}/{n_rows} ({100*i/n_rows:.0f}%)")

print(f"    Row {n_rows}/{n_rows} (100%)")

n_valid = np.sum(~np.isnan(depth_grid))
n_total = depth_grid.size
print(f"  Valid grid points: {n_valid:,} / {n_total:,} "
      f"({100 * n_valid / n_total:.1f}%)")
print(f"  Depth range: {np.nanmin(depth_grid):.1f} to {np.nanmax(depth_grid):.1f} m")
print()

# =====================================================================
# CONVERT TO POSITIVE DEPTH (SCHISM convention)
# =====================================================================

# M7021 鉛直値 is positive depth; we made it negative for interpolation (land=0, ocean<0)
# SCHISM uses positive depth for ocean. Convert: depth_schism = -depth_grid (for ocean)
# But we also need to handle land (interpolated depth > 0 near coast)
depth_positive = -depth_grid  # Now positive = ocean, negative = land
depth_positive[depth_positive < 0] = np.nan  # Mask land areas

print(f"SCHISM-convention depth (positive = ocean):")
print(f"  Range: {np.nanmin(depth_positive):.1f} to {np.nanmax(depth_positive):.1f} m")
print()

# =====================================================================
# SAVE OUTPUT
# =====================================================================

print("Saving gridded bathymetry...")

output_data = {
    'depth': depth_positive,         # positive = ocean depth (SCHISM convention)
    'depth_raw': depth_grid,         # raw interpolated (negative = ocean)
    'lon': grid_lon,
    'lat': grid_lat,
    'grid_lon': grid_lon_2d,
    'grid_lat': grid_lat_2d,
    'resolution_m': GRID_RESOLUTION_M,
    'domain': DOMAIN,
    'n_contour_points': len(all_points),
    'interp_method': INTERP_METHOD,
}

with open(OUTPUT_PATH, 'wb') as f:
    pickle.dump(output_data, f)

print(f"  Saved to: {OUTPUT_PATH}")
print()

# =====================================================================
# VISUALIZATION
# =====================================================================

print("Creating visualization...")

fig, axes = plt.subplots(1, 3, figsize=(18, 6))

# Plot 1: Sampled contour points
ax = axes[0]
sc = ax.scatter(all_points[:, 0], all_points[:, 1], c=all_points[:, 2],
                s=0.1, cmap='viridis', vmin=-200, vmax=0)
ax.set_title(f'Sampled Contour Points (n={len(all_points):,})')
ax.set_xlabel('Longitude')
ax.set_ylabel('Latitude')
ax.set_aspect('equal')
plt.colorbar(sc, ax=ax, label='Depth (m, negative=ocean)')

# Plot 2: Interpolated grid
ax = axes[1]
im = ax.pcolormesh(grid_lon_2d, grid_lat_2d, depth_positive,
                   cmap='viridis', shading='auto', vmin=0, vmax=200)
ax.set_title(f'Interpolated Grid ({GRID_RESOLUTION_M:.0f}m)')
ax.set_xlabel('Longitude')
ax.set_ylabel('Latitude')
ax.set_aspect('equal')
plt.colorbar(im, ax=ax, label='Depth (m, SCHISM positive)')

# Plot 3: Shallow detail (0-50m)
ax = axes[2]
im = ax.pcolormesh(grid_lon_2d, grid_lat_2d, depth_positive,
                   cmap='viridis', shading='auto', vmin=0, vmax=50)
ax.set_title('Shallow Detail (0–50m)')
ax.set_xlabel('Longitude')
ax.set_ylabel('Latitude')
ax.set_aspect('equal')
plt.colorbar(im, ax=ax, label='Depth (m)')

plt.tight_layout()
fig_path = os.path.join(INPUT_DATA_DIR, 'ishigaki_bathymetry_grid.png')
plt.savefig(fig_path, dpi=200)
print(f"  Figure saved to: {fig_path}")
print()

print("=" * 70)
print("CONTOUR TO GRID CONVERSION COMPLETE")
print("=" * 70)
