#!/usr/bin/env python3
"""
Phase 1b: Merge M7021-interpolated bathymetry with GEBCO for offshore areas.

Adapted from Solomon Islands merge_bathymetry.py.
Uses distance-weighted blending between M7021 nearshore data and GEBCO offshore data.

Input:  ishigaki_bathymetry_grid.pkl (from contour_to_grid.py)
        GEBCO NetCDF (downloaded separately)
        Optionally: additional high-res datasets from collaborators
Output: merged_bathymetry.pkl
"""

import os
import numpy as np
import xarray as xr
import pickle
from scipy.interpolate import RegularGridInterpolator
from scipy.spatial import cKDTree
import matplotlib.pyplot as plt

print("=" * 70)
print("Merge M7021 + GEBCO Bathymetry for Ishigaki Island")
print("=" * 70)
print()

# =====================================================================
# CONFIGURATION
# =====================================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INPUT_DATA_DIR = os.path.join(BASE_DIR, 'input_data')

# M7021 interpolated grid (from contour_to_grid.py)
M7021_GRID_PATH = os.path.join(INPUT_DATA_DIR, 'ishigaki_bathymetry_grid.pkl')

# GEBCO data — download from https://www.gebco.net/data_and_products/gridded_bathymetry_data/
# Select area: N=25.0, S=24.0, W=123.5, E=125.0
GEBCO_PATH = os.path.join(INPUT_DATA_DIR, 'gebco_ishigaki.nc')

# Output
OUTPUT_PATH = os.path.join(INPUT_DATA_DIR, 'merged_bathymetry.pkl')

# Blending buffer distance (degrees, ~2km)
BUFFER_DISTANCE_DEG = 0.018

# Blending zone width (degrees, ~500m)
BLEND_ZONE_DEG = 0.005

# Model domain (slightly larger than M7021 domain for offshore boundary)
MODEL_DOMAIN = {
    'lon_min': 124.0,
    'lon_max': 124.6,
    'lat_min': 24.2,
    'lat_max': 24.65,
}

# Optional additional high-res bathymetry sources (paths to pkl/nc files)
# Add entries here when collaborator data becomes available:
#   {'name': 'Kabira Bay', 'path': '...', 'priority': 1}
ADDITIONAL_SOURCES = []

print(f"M7021 grid: {M7021_GRID_PATH}")
print(f"GEBCO data: {GEBCO_PATH}")
print(f"Blend buffer: {BUFFER_DISTANCE_DEG * 111:.1f} km")
print(f"Blend zone width: {BLEND_ZONE_DEG * 111000:.0f} m")
print()

# =====================================================================
# LOAD M7021 GRIDDED DATA
# =====================================================================

print("Loading M7021 interpolated grid...")
with open(M7021_GRID_PATH, 'rb') as f:
    m7021 = pickle.load(f)

m7021_depth = m7021['depth']        # positive = ocean (SCHISM convention)
m7021_lon = m7021['grid_lon']
m7021_lat = m7021['grid_lat']
m7021_lon_1d = m7021['lon']
m7021_lat_1d = m7021['lat']

print(f"  Grid shape: {m7021_depth.shape}")
print(f"  Extent: lon [{m7021_lon_1d.min():.4f}, {m7021_lon_1d.max():.4f}], "
      f"lat [{m7021_lat_1d.min():.4f}, {m7021_lat_1d.max():.4f}]")
print(f"  Resolution: ~{m7021['resolution_m']:.0f} m")
valid_m7021 = ~np.isnan(m7021_depth)
print(f"  Valid points: {np.sum(valid_m7021):,} / {m7021_depth.size:,}")
print()

# =====================================================================
# LOAD GEBCO DATA
# =====================================================================

if not os.path.exists(GEBCO_PATH):
    print(f"ERROR: GEBCO file not found at {GEBCO_PATH}")
    print()
    print("Please download GEBCO data:")
    print("  1. Go to https://www.gebco.net/data_and_products/gridded_bathymetry_data/")
    print("  2. Select area: N=25.0, S=24.0, W=123.5, E=125.0")
    print("  3. Download NetCDF and save as:")
    print(f"     {GEBCO_PATH}")
    print()
    print("Alternatively, download via command line:")
    print("  # GEBCO 2024 Sub-Ice Topo/Bathy")
    print("  # Use the GEBCO grid download tool")
    raise SystemExit(1)

print("Loading GEBCO bathymetry...")
gebco_ds = xr.open_dataset(GEBCO_PATH)
gebco_lon = gebco_ds.lon.values
gebco_lat = gebco_ds.lat.values
gebco_elevation = gebco_ds.elevation.values  # negative = ocean, positive = land

print(f"  Grid shape: {gebco_elevation.shape}")
print(f"  Extent: lon [{gebco_lon.min():.4f}, {gebco_lon.max():.4f}], "
      f"lat [{gebco_lat.min():.4f}, {gebco_lat.max():.4f}]")
print(f"  Resolution: ~{(gebco_lon[1] - gebco_lon[0]) * 111000:.0f} m")
print()

# Convert GEBCO to positive depth (SCHISM convention)
gebco_depth = -gebco_elevation  # positive = ocean
gebco_depth[gebco_depth < 0] = 0  # clip land to 0

# =====================================================================
# BUILD MERGED GRID
# =====================================================================

print("Building merged bathymetry grid...")

# Use the M7021 grid as the base for the nearshore area.
# For points where M7021 has valid data, use M7021.
# For points where M7021 is NaN (outside contour coverage), use GEBCO.
# Apply distance-weighted blending at the boundary.

# Create GEBCO interpolator
gebco_interpolator = RegularGridInterpolator(
    (gebco_lat, gebco_lon),
    gebco_depth,
    method='linear',
    bounds_error=False,
    fill_value=0.0,
)

# Interpolate GEBCO to M7021 grid
print("  Interpolating GEBCO to M7021 grid resolution...")
gebco_on_m7021 = gebco_interpolator(
    np.column_stack([m7021_lat.ravel(), m7021_lon.ravel()])
).reshape(m7021_depth.shape)

# Build KD-tree of valid M7021 points for distance calculation
print("  Computing distance field from M7021 valid data...")
valid_coords = np.column_stack([
    m7021_lon[valid_m7021].ravel(),
    m7021_lat[valid_m7021].ravel(),
])
valid_tree = cKDTree(valid_coords)

all_coords = np.column_stack([
    m7021_lon.ravel(),
    m7021_lat.ravel(),
])
distances, _ = valid_tree.query(all_coords)
distances = distances.reshape(m7021_depth.shape)

# Create blending weights
# - Where M7021 is valid: weight = 1.0 (use M7021)
# - Within BLEND_ZONE_DEG of M7021 boundary: smooth blend
# - Beyond blend zone: weight = 0.0 (use GEBCO)
print("  Computing blending weights...")
weights = np.zeros_like(m7021_depth)
weights[valid_m7021] = 1.0

blend_mask = (~valid_m7021) & (distances < BLEND_ZONE_DEG)
if np.any(blend_mask):
    blend_distances = distances[blend_mask]
    weights[blend_mask] = 1.0 - (blend_distances / BLEND_ZONE_DEG)
    weights[blend_mask] = np.clip(weights[blend_mask], 0, 1)

# Merge: weighted combination
# For valid M7021 points, use M7021 depth directly
# For blend zone, interpolate between M7021 nearest value and GEBCO
merged_depth = gebco_on_m7021.copy()

# Where M7021 is valid, use it directly
merged_depth[valid_m7021] = m7021_depth[valid_m7021]

# In blend zone, use nearest M7021 value blended with GEBCO
if np.any(blend_mask):
    _, nearest_idx = valid_tree.query(all_coords[blend_mask.ravel()])
    m7021_nearest = m7021_depth[valid_m7021].ravel()[nearest_idx]
    gebco_values = gebco_on_m7021[blend_mask]
    blend_w = weights[blend_mask]
    merged_depth[blend_mask] = blend_w * m7021_nearest + (1 - blend_w) * gebco_values

n_m7021 = np.sum(valid_m7021)
n_blend = np.sum(blend_mask)
n_gebco = merged_depth.size - n_m7021 - n_blend

print(f"  M7021 data: {n_m7021:,} points ({100 * n_m7021 / merged_depth.size:.1f}%)")
print(f"  Blend zone: {n_blend:,} points ({100 * n_blend / merged_depth.size:.1f}%)")
print(f"  GEBCO only: {n_gebco:,} points ({100 * n_gebco / merged_depth.size:.1f}%)")
print(f"  Merged depth range: {np.nanmin(merged_depth):.1f} – {np.nanmax(merged_depth):.1f} m")
print()

# =====================================================================
# PREPARE GEBCO GRID FOR OUTER DOMAIN
# =====================================================================

print("Preparing GEBCO grid for outer domain...")
gebco_grid_lon, gebco_grid_lat = np.meshgrid(gebco_lon, gebco_lat)
print(f"  GEBCO grid shape: {gebco_grid_lon.shape}")
print()

# =====================================================================
# SAVE OUTPUT
# =====================================================================

print("Saving merged bathymetry...")

output_data = {
    'nearshore': {
        'depth': merged_depth,
        'lon': m7021_lon_1d,
        'lat': m7021_lat_1d,
        'grid_lon': m7021_lon,
        'grid_lat': m7021_lat,
        'resolution_m': m7021['resolution_m'],
        'weights': weights,
    },
    'offshore': {
        'depth': gebco_depth,
        'lon': gebco_lon,
        'lat': gebco_lat,
        'grid_lon': gebco_grid_lon,
        'grid_lat': gebco_grid_lat,
        'resolution_m': (gebco_lon[1] - gebco_lon[0]) * 111000,
    },
    'metadata': {
        'model_domain': MODEL_DOMAIN,
        'buffer_distance_km': BUFFER_DISTANCE_DEG * 111,
        'blend_zone_m': BLEND_ZONE_DEG * 111000,
        'n_m7021': int(n_m7021),
        'n_blend': int(n_blend),
        'n_gebco': int(n_gebco),
        'additional_sources': [s['name'] for s in ADDITIONAL_SOURCES],
    },
}

with open(OUTPUT_PATH, 'wb') as f:
    pickle.dump(output_data, f)

print(f"  Saved to: {OUTPUT_PATH}")
print()

# =====================================================================
# VISUALIZATION
# =====================================================================

print("Creating visualization...")

fig, axes = plt.subplots(2, 2, figsize=(14, 12))

# Plot 1: M7021 only
ax = axes[0, 0]
im = ax.pcolormesh(m7021_lon, m7021_lat, m7021_depth,
                   cmap='viridis', shading='auto', vmin=0, vmax=200)
ax.set_title('M7021 Interpolated (nearshore)')
ax.set_aspect('equal')
plt.colorbar(im, ax=ax, label='Depth (m)')

# Plot 2: GEBCO only (same extent)
ax = axes[0, 1]
im = ax.pcolormesh(gebco_grid_lon, gebco_grid_lat, gebco_depth,
                   cmap='viridis', shading='auto', vmin=0, vmax=200)
ax.set_xlim(MODEL_DOMAIN['lon_min'], MODEL_DOMAIN['lon_max'])
ax.set_ylim(MODEL_DOMAIN['lat_min'], MODEL_DOMAIN['lat_max'])
ax.set_title('GEBCO (same extent)')
ax.set_aspect('equal')
plt.colorbar(im, ax=ax, label='Depth (m)')

# Plot 3: Merged result
ax = axes[1, 0]
im = ax.pcolormesh(m7021_lon, m7021_lat, merged_depth,
                   cmap='viridis', shading='auto', vmin=0, vmax=200)
ax.set_title('Merged (M7021 + GEBCO)')
ax.set_aspect('equal')
plt.colorbar(im, ax=ax, label='Depth (m)')

# Plot 4: Blending weights
ax = axes[1, 1]
im = ax.pcolormesh(m7021_lon, m7021_lat, weights,
                   cmap='RdYlBu', shading='auto', vmin=0, vmax=1)
ax.set_title('Blending Weights (1=M7021, 0=GEBCO)')
ax.set_aspect('equal')
plt.colorbar(im, ax=ax, label='Weight')

plt.tight_layout()
fig_path = os.path.join(INPUT_DATA_DIR, 'merged_bathymetry.png')
plt.savefig(fig_path, dpi=200)
print(f"  Figure saved to: {fig_path}")

print()
print("=" * 70)
print("BATHYMETRY MERGING COMPLETE")
print("=" * 70)
