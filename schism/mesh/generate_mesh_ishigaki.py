#!/usr/bin/env python3
"""
Phase 3: SCHISM Mesh Generation for Ishigaki Island.

Generates a variable-resolution triangular mesh using Gmsh frontal-Delaunay
(Algorithm 6) with a PostView background size field. Resolution ranges from
5m at coast/stream mouths to 2km at ~20km offshore.

Closely follows Solomon Islands generate_mesh_raster.py with adaptations:
- M7021 point cloud bathymetry (no dual raster)
- Stream mouth / reef / mangrove points in distance field
- Ishigaki-specific domain and resolution parameters
- OSM coastline fallback for fragmented M7021 polygons

Input:
  ../bathymetry/input_data/ishigaki_bathymetry_points.pkl  (Phase 1)
  ../bathymetry/input_data/ishigaki_coastline.pkl          (Phase 2a)
  ../bathymetry/input_data/ishigaki_reef.pkl               (Phase 2b)
  ../bathymetry/input_data/ishigaki_mangrove.pkl           (Phase 2b)
  ../bathymetry/input_data/ishigaki_stream_mouths.pkl      (Phase 2b)
  ../bathymetry/input_data/ishigaki_lowtide_line.pkl       (Phase 1, M7021 低潮線)
Output:
  hgrid.gr3  (SCHISM horizontal grid, lon/lat, positive depth)
"""

import os
import sys
import numpy as np
import pickle
import geopandas as gpd
from scipy.spatial import cKDTree
from scipy.interpolate import griddata
from pyproj import Proj, Transformer
from datetime import datetime
import gmsh
from shapely.geometry import (
    box, Polygon, MultiPolygon, LineString, MultiLineString, Point,
)
from shapely.validation import make_valid
from shapely.ops import unary_union, polygonize, linemerge
from collections import defaultdict

# Force unbuffered output
sys.stdout = os.fdopen(sys.stdout.fileno(), 'w', 1)

# =====================================================================
# LOGGING (adapted from Solomon generate_mesh_raster.py)
# =====================================================================
base_path = os.path.dirname(os.path.abspath(__file__))
log_file = os.path.join(base_path, 'mesh_generation.log')
status_file = os.path.join(base_path, 'mesh_generation.status')


def log(msg, level="INFO"):
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    log_msg = f"[{timestamp}] [{level:7s}] {msg}"
    print(log_msg)
    try:
        with open(log_file, 'a') as f:
            f.write(log_msg + '\n')
            f.flush()
        with open(status_file, 'w') as f:
            f.write(f"{timestamp} | {level} | {msg}\n")
    except Exception:
        pass


def get_mem():
    try:
        with open('/proc/meminfo', 'r') as f:
            lines = f.readlines()
            total = int([l for l in lines if 'MemTotal' in l][0].split()[1])
            avail = int([l for l in lines if 'MemAvailable' in l][0].split()[1])
        return f"{(total - avail) / (1024 * 1024):.1f} GB"
    except Exception:
        return "N/A"


# =====================================================================
# UTILITY FUNCTIONS (from Solomon generate_mesh_raster.py)
# =====================================================================

def filter_vertices_min_dist(coords_2d, min_dist):
    """Remove polygon vertices closer than min_dist apart (projected metres)."""
    if len(coords_2d) < 4:
        return coords_2d
    kept = [coords_2d[0]]
    for pt in coords_2d[1:-1]:
        if np.linalg.norm(pt - kept[-1]) >= min_dist:
            kept.append(pt)
    if len(kept) >= 3:
        if np.linalg.norm(kept[-1] - kept[0]) < min_dist:
            kept.pop()
    if len(kept) < 3:
        return coords_2d
    kept.append(kept[0])
    return np.array(kept)


def filter_short_segments(coords, min_len=10.0):
    """Remove segments shorter than min_len to avoid GMSH edge recovery errors."""
    if len(coords) < 4:
        return coords
    kept = [coords[0]]
    for i in range(1, len(coords)):
        d = np.linalg.norm(coords[i] - kept[-1])
        if d >= min_len:
            kept.append(coords[i])
    if len(kept) < 3:
        return coords
    if np.linalg.norm(kept[-1] - kept[0]) < min_len and len(kept) > 3:
        kept.pop()
    if len(kept) < 3:
        return coords
    kept.append(kept[0])
    return np.array(kept)


def densify_box(lon0, lat0, lon1, lat1, step=0.01):
    """Create domain polygon with densified edges for accurate projection."""
    pts = []
    for x in np.arange(lon0, lon1, step):
        pts.append((x, lat0))
    for y in np.arange(lat0, lat1, step):
        pts.append((lon1, y))
    for x in np.arange(lon1, lon0, -step):
        pts.append((x, lat1))
    for y in np.arange(lat1, lat0, -step):
        pts.append((lon0, y))
    return Polygon(pts)


def download_osm_land_polygons(domain, pad=0.02):
    """
    Download OSM coastline ways and polygonize to get land polygons.
    Fallback for when M7021-based coastline is fragmented.
    """
    import requests

    padded = {
        'lon_min': domain['lon_min'] - pad,
        'lon_max': domain['lon_max'] + pad,
        'lat_min': domain['lat_min'] - pad,
        'lat_max': domain['lat_max'] + pad,
    }

    query = f"""
    [out:json][timeout:120];
    way["natural"="coastline"]
      ({padded['lat_min']},{padded['lon_min']},
       {padded['lat_max']},{padded['lon_max']});
    out body; >; out skel qt;
    """

    log("  Querying Overpass API for coastline ways...")
    response = requests.post(
        "https://overpass-api.de/api/interpreter",
        data={'data': query}, timeout=180,
    )
    response.raise_for_status()
    data = response.json()

    nodes = {}
    for elem in data['elements']:
        if elem['type'] == 'node':
            nodes[elem['id']] = (elem['lon'], elem['lat'])

    lines = []
    for elem in data['elements']:
        if elem['type'] == 'way':
            coords = [nodes[nid] for nid in elem['nodes'] if nid in nodes]
            if len(coords) >= 2:
                lines.append(LineString(coords))

    log(f"  Downloaded {len(lines)} coastline ways")

    # Merge connected lines
    merged = linemerge(MultiLineString(lines))
    if isinstance(merged, LineString):
        merged_lines = [merged]
    elif isinstance(merged, MultiLineString):
        merged_lines = list(merged.geoms)
    else:
        merged_lines = [merged]
    log(f"  After merge: {len(merged_lines)} line(s)")

    # Clip to domain and add boundary for ring closure
    domain_box = box(domain['lon_min'], domain['lat_min'],
                     domain['lon_max'], domain['lat_max'])
    clipped = []
    for line in merged_lines:
        c = line.intersection(domain_box)
        if c.is_empty:
            continue
        if c.geom_type == 'LineString':
            clipped.append(c)
        elif c.geom_type == 'MultiLineString':
            clipped.extend(g for g in c.geoms if not g.is_empty)
    clipped.append(domain_box.boundary)

    polygons = list(polygonize(clipped))
    log(f"  Polygonized: {len(polygons)} polygons")

    if not polygons:
        return None

    # Largest polygon = ocean (domain fills most of the area); rest = land
    polygons.sort(key=lambda p: p.area, reverse=True)
    land_polys = []
    for poly in polygons[1:]:
        area_km2 = poly.area * (111 * np.cos(np.radians(24.4))) * 111
        if area_km2 > 0.01:  # > 10,000 m²
            land_polys.append(poly)

    total = sum(
        p.area * (111 * np.cos(np.radians(24.4))) * 111 for p in land_polys
    )
    log(f"  Land polygons: {len(land_polys)}, total area: {total:.1f} km²")

    if not land_polys:
        return None

    gdf = gpd.GeoDataFrame(
        {'area_km2': [
            p.area * (111 * np.cos(np.radians(24.4))) * 111 for p in land_polys
        ]},
        geometry=land_polys,
        crs='EPSG:4326',
    )
    return gdf


# =====================================================================
# CONFIGURATION
# =====================================================================
input_dir = os.path.join(os.path.dirname(base_path), 'bathymetry', 'input_data')
bathy_path = os.path.join(input_dir, 'ishigaki_bathymetry_points.pkl')
coastline_path = os.path.join(input_dir, 'ishigaki_coastline.pkl')
reef_path = os.path.join(input_dir, 'ishigaki_reef.pkl')
mangrove_path = os.path.join(input_dir, 'ishigaki_mangrove.pkl')
stream_mouths_path = os.path.join(input_dir, 'ishigaki_stream_mouths.pkl')
lowtide_path = os.path.join(input_dir, 'ishigaki_lowtide_line.pkl')
output_hgrid = os.path.join(base_path, 'hgrid.gr3')

# Domain (must match Phase 1 bathymetry extraction)
DOMAIN = {
    'lon_min': 123.96,
    'lon_max': 124.44,
    'lat_min': 24.21,
    'lat_max': 24.71,
}

# Mesh resolution parameters
MIN_SIZE = 10.0        # metres — minimum element size at coast/stream mouths
REEF_MIN_SIZE = 30.0   # metres — minimum at reef edges (低潮線/OSM reef)
MAX_SIZE = 2000.0      # metres — maximum element size far offshore
EXPANSION_RATE = 0.1   # metres of size increase per metre of distance from coast
MESH_SIZE_MIN = 5.0    # metres — hard boundary floor; piers are all ≥10m wide

# Size field raster resolution (dual-resolution, same approach as Solomon)
# 50m fine raster is sufficient because the size field varies linearly
# (EXPANSION_RATE * distance) — linear interpolation by PostView is exact.
RASTER_RES_FINE = 50.0     # metres — fine raster near coast
RASTER_RES_COARSE = 200.0  # metres — coarse raster offshore
RASTER_BUFFER = 5000.0     # metres — fine raster extends this far from coast

# Projection: equidistant conic centred on domain (same as Solomon)
proj_string = (
    f"+proj=eqdc +lat_1={DOMAIN['lat_max']} +lat_2={DOMAIN['lat_min']} "
    f"+lat_0={(DOMAIN['lat_max'] + DOMAIN['lat_min']) / 2} "
    f"+lon_0={(DOMAIN['lon_min'] + DOMAIN['lon_max']) / 2} "
    f"+x_0=0 +y_0=0 +datum=WGS84 +units=m +no_defs"
)
projection = Proj(proj_string)
transformer = Transformer.from_proj(
    Proj("epsg:4326"), projection, always_xy=True)
transformer_inv = Transformer.from_proj(
    projection, Proj("epsg:4326"), always_xy=True)

if os.path.exists(log_file):
    os.remove(log_file)

log("=" * 60)
log("SCHISM Mesh Generator — Ishigaki Island")
log("=" * 60)
log(f"Domain: lon [{DOMAIN['lon_min']}, {DOMAIN['lon_max']}], "
    f"lat [{DOMAIN['lat_min']}, {DOMAIN['lat_max']}]")
log(f"Resolution: {MIN_SIZE}m (coast), {REEF_MIN_SIZE}m (reef) -> {MAX_SIZE}m (offshore)")
log(f"Expansion rate: {EXPANSION_RATE}")
log(f"Mesh size floor: {MESH_SIZE_MIN}m")
log("")

# =====================================================================
# PHASE 1: DATA LOADING
# =====================================================================
log("PHASE 1: LOADING DATA", level="START")

# Bathymetry point cloud
with open(bathy_path, 'rb') as f:
    bp = pickle.load(f)
log(f"  Bathymetry: {len(bp['lon']):,} points, "
    f"depth {bp['depth'].min():.0f}-{bp['depth'].max():.0f} m")

# Coastline polygons (loaded from the robust PKL generated in Phase 2a)
with open(coastline_path, 'rb') as f:
    coastline_gdf = pickle.load(f)
coast_area = coastline_gdf['area_km2'].sum()
log(f"  Coastline: {len(coastline_gdf)} polygons, {coast_area:.1f} km2")

if coast_area < 200:
    log(f"  Coastline area ({coast_area:.1f} km2) is lower than expected (~222 km2)",
        level="WARN")

# Reef polygons
reef_gdf = None
if os.path.exists(reef_path):
    with open(reef_path, 'rb') as f:
        reef_gdf = pickle.load(f)
    log(f"  Reef: {len(reef_gdf)} polygons")

# Mangrove polygons
mangrove_gdf = None
if os.path.exists(mangrove_path):
    with open(mangrove_path, 'rb') as f:
        mangrove_gdf = pickle.load(f)
    log(f"  Mangrove: {len(mangrove_gdf)} polygons")

# Stream mouth points
stream_mouths_gdf = None
if os.path.exists(stream_mouths_path):
    with open(stream_mouths_path, 'rb') as f:
        stream_mouths_gdf = pickle.load(f)
    log(f"  Stream mouths: {len(stream_mouths_gdf)} points")

# Low-tide line (低潮線) from M7021 — detailed reef edge geometry
lowtide_gdf = None
if os.path.exists(lowtide_path):
    with open(lowtide_path, 'rb') as f:
        lowtide_gdf = pickle.load(f)
    log(f"  Low-tide line (低潮線): {len(lowtide_gdf)} lines")

log(f"Data loaded. Memory: {get_mem()}")

# =====================================================================
# PHASE 2: SIZE FIELD (KD-Tree distance, same approach as Solomon)
# =====================================================================
log("PHASE 2: CREATING VARIABLE-RESOLUTION SIZE FIELD", level="START")

# Project domain corners to metres
x0, y0 = transformer.transform(DOMAIN['lon_min'], DOMAIN['lat_min'])
x1, y1 = transformer.transform(DOMAIN['lon_max'], DOMAIN['lat_max'])
log(f"  Projected domain: ({x0:.0f}, {y0:.0f}) to ({x1:.0f}, {y1:.0f}) m")

# ------------------------------------------------------------------
# 2a. Extract coast / reef / mangrove / stream-mouth points for KD-Tree
#     Coast + mangrove + streams → MIN_SIZE (10m)
#     OSM reef + 低潮線 → REEF_MIN_SIZE (30m, yields to coast if finer)
# ------------------------------------------------------------------
coast_pts = []
reef_pts = []
all_island_polys = []

# Coast points from coastline polygons
for geom in coastline_gdf.geometry:
    if not geom:
        continue
    polys = [geom] if geom.geom_type == 'Polygon' else list(geom.geoms)
    for poly in polys:
        minx, miny, maxx, maxy = poly.bounds
        if (maxx < DOMAIN['lon_min'] or minx > DOMAIN['lon_max'] or
                maxy < DOMAIN['lat_min'] or miny > DOMAIN['lat_max']):
            continue
        # Use half MIN_SIZE for simplification to preserve narrow channel geometry
        simple = poly.simplify(
            MIN_SIZE / 2 / 111320.0, preserve_topology=True)
        coords = np.array(simple.exterior.coords)
        px, py = transformer.transform(coords[:, 0], coords[:, 1])
        coast_pts.extend(np.column_stack((px, py)))
        all_island_polys.append(poly)

# Additional coast points from bathymetry point cloud (depth == 0)
coast_mask = bp['depth'] == 0
if np.any(coast_mask):
    cx, cy = transformer.transform(
        bp['lon'][coast_mask], bp['lat'][coast_mask])
    coast_pts.extend(np.column_stack((cx, cy)))
    log(f"  Added {np.sum(coast_mask):,} coast points from bathymetry "
        f"point cloud (depth=0)")

# Reef boundary points → reef_pts (REEF_MIN_SIZE)
if reef_gdf is not None:
    for geom in reef_gdf.geometry:
        if not geom or geom.is_empty:
            continue
        polys = [geom] if geom.geom_type == 'Polygon' else list(geom.geoms)
        for poly in polys:
            minx, miny, maxx, maxy = poly.bounds
            if (maxx < DOMAIN['lon_min'] or minx > DOMAIN['lon_max'] or
                    maxy < DOMAIN['lat_min'] or miny > DOMAIN['lat_max']):
                continue
            simple = poly.simplify(
                REEF_MIN_SIZE / 111320.0, preserve_topology=True)
            coords = np.array(simple.exterior.coords)
            px, py = transformer.transform(coords[:, 0], coords[:, 1])
            reef_pts.extend(np.column_stack((px, py)))

# Mangrove boundary points
if mangrove_gdf is not None:
    for geom in mangrove_gdf.geometry:
        if not geom or geom.is_empty:
            continue
        polys = [geom] if geom.geom_type == 'Polygon' else list(geom.geoms)
        for poly in polys:
            coords = np.array(poly.exterior.coords)
            px, py = transformer.transform(coords[:, 0], coords[:, 1])
            coast_pts.extend(np.column_stack((px, py)))

# Stream mouth points (extra refinement near river outlets)
if stream_mouths_gdf is not None:
    for geom in stream_mouths_gdf.geometry:
        if geom and not geom.is_empty:
            px, py = transformer.transform(geom.x, geom.y)
            coast_pts.append([px, py])

# Low-tide line (低潮線) → reef_pts (REEF_MIN_SIZE)
if lowtide_gdf is not None:
    n_lt = 0
    for geom in lowtide_gdf.geometry:
        if not geom or geom.is_empty:
            continue
        simple = geom.simplify(
            REEF_MIN_SIZE / 2 / 111320.0, preserve_topology=True)
        lines = ([simple] if simple.geom_type == 'LineString'
                 else list(simple.geoms))
        for line in lines:
            if line.is_empty or line.length == 0:
                continue
            coords = np.array(line.coords)
            px, py = transformer.transform(coords[:, 0], coords[:, 1])
            reef_pts.extend(np.column_stack((px, py)))
            n_lt += len(coords)
    log(f"  Added {n_lt:,} low-tide line (低潮線) points to reef KD-Tree")

coast_pts = np.array(coast_pts)
reef_pts = np.array(reef_pts) if reef_pts else np.empty((0, 2))
log(f"  Coast KD-Tree points: {len(coast_pts):,} (MIN_SIZE={MIN_SIZE}m)")
log(f"  Reef KD-Tree points:  {len(reef_pts):,} (REEF_MIN_SIZE={REEF_MIN_SIZE}m)")

# ------------------------------------------------------------------
# 2b. Build KD-Trees and dual-resolution raster (same as Solomon)
# ------------------------------------------------------------------
coast_tree = cKDTree(coast_pts)
reef_tree = cKDTree(reef_pts) if len(reef_pts) > 0 else None

# Fine raster region: bounding box of all refinement points + buffer
all_ref_pts = (np.vstack((coast_pts, reef_pts)) if len(reef_pts) > 0
               else coast_pts)
coast_proj_bounds = [
    all_ref_pts[:, 0].min(), all_ref_pts[:, 1].min(),
    all_ref_pts[:, 0].max(), all_ref_pts[:, 1].max(),
]
fine_x0 = coast_proj_bounds[0] - RASTER_BUFFER
fine_y0 = coast_proj_bounds[1] - RASTER_BUFFER
fine_x1 = coast_proj_bounds[2] + RASTER_BUFFER
fine_y1 = coast_proj_bounds[3] + RASTER_BUFFER

# Coarse raster (full domain)
cx_arr = np.arange(x0, x1 + RASTER_RES_COARSE, RASTER_RES_COARSE)
cy_arr = np.arange(y0, y1 + RASTER_RES_COARSE, RASTER_RES_COARSE)
CX, CY = np.meshgrid(cx_arr, cy_arr)
c_pts = np.column_stack((CX.ravel(), CY.ravel()))

# Fine raster (near coast)
fx_arr = np.arange(fine_x0, fine_x1 + RASTER_RES_FINE, RASTER_RES_FINE)
fy_arr = np.arange(fine_y0, fine_y1 + RASTER_RES_FINE, RASTER_RES_FINE)
FX, FY = np.meshgrid(fx_arr, fy_arr)
f_pts = np.column_stack((FX.ravel(), FY.ravel()))

# Remove coarse points within fine region (avoid overlap)
mask = ((c_pts[:, 0] >= fine_x0) & (c_pts[:, 0] <= fine_x1) &
        (c_pts[:, 1] >= fine_y0) & (c_pts[:, 1] <= fine_y1))
all_sf_pts = np.vstack((c_pts[~mask], f_pts))
n_coarse = int(np.sum(~mask))
n_fine = len(f_pts)
log(f"  Size field points: {len(all_sf_pts):,} "
    f"(coarse: {n_coarse:,}, fine: {n_fine:,})")

# ------------------------------------------------------------------
# 2c. Query KD-Tree and compute target sizes
# ------------------------------------------------------------------
log("  Querying coast KD-Tree...")
coast_dists, _ = coast_tree.query(all_sf_pts, workers=-1)
coast_sizes = np.maximum(
    MIN_SIZE, MIN_SIZE + np.maximum(0, coast_dists) * EXPANSION_RATE)

if reef_tree is not None:
    log("  Querying reef KD-Tree...")
    reef_dists, _ = reef_tree.query(all_sf_pts, workers=-1)
    reef_sizes = np.maximum(
        REEF_MIN_SIZE, REEF_MIN_SIZE + np.maximum(0, reef_dists) * EXPANSION_RATE)
    target_sizes = np.minimum(coast_sizes, reef_sizes)
else:
    target_sizes = coast_sizes

target_sizes = np.minimum(target_sizes, MAX_SIZE)

log(f"  Final size field: {target_sizes.min():.1f} - {target_sizes.max():.1f} m")
log(f"Phase 2 Complete. Memory: {get_mem()}")

# =====================================================================
# PHASE 3: GMSH GEOMETRY (from Solomon, adapted for Ishigaki)
# =====================================================================
log("PHASE 3: GMSH GEOMETRY SETUP", level="START")

gmsh.initialize()
gmsh.option.setNumber("General.NumThreads", 4)
gmsh.option.setNumber("General.Terminal", 1)
gmsh.model.add("SCHISM_ISHIGAKI")
geo = gmsh.model.geo

# ------------------------------------------------------------------
# 3a. Project island polygons and merge with buffer/debuffer
# ------------------------------------------------------------------
proj_islands = []
for poly in all_island_polys:
    if not poly.is_valid:
        poly = make_valid(poly)
    shells = ([poly.exterior] if poly.geom_type == 'Polygon'
              else [p.exterior for p in poly.geoms])
    for shell in shells:
        coords = np.array(shell.coords)
        px, py = transformer.transform(coords[:, 0], coords[:, 1])
        proj_p = Polygon(np.column_stack((px, py)))
        if not proj_p.is_valid:
            proj_p = make_valid(proj_p)
        proj_islands.append(proj_p)

# Merge islands (buffer/debuffer closes small gaps in fragmented coastline)
# Keep buffer small (5m) to preserve narrow channels in ports and
# between islands — critical for nearshore pesticide transport
buf = 5.0
merged_land = unary_union(proj_islands).buffer(buf).buffer(-buf).buffer(0)
# Simplify with MESH_SIZE_MIN tolerance to remove sub-floor wiggles that
# would otherwise cross the domain boundary multiple times — each crossing
# creates an intersection vertex that Gmsh meshes into a degenerate
# (0° angle) triangle.  MESH_SIZE_MIN (5m) is the mesh floor, so finer
# features can't be resolved anyway.
merged_land = merged_land.simplify(MESH_SIZE_MIN, preserve_topology=True)
merged_land = make_valid(merged_land)
land_area_km2 = merged_land.area / 1e6
log(f"  Merged land: {land_area_km2:.1f} km2 "
    f"(buffer={buf:.0f}m, simplify={MESH_SIZE_MIN:.0f}m)")

# ------------------------------------------------------------------
# 3b. Create domain polygon (densified for projection accuracy)
# ------------------------------------------------------------------
domain_poly_lonlat = densify_box(
    DOMAIN['lon_min'], DOMAIN['lat_min'],
    DOMAIN['lon_max'], DOMAIN['lat_max'])
ext_coords = np.array(domain_poly_lonlat.exterior.coords)
px, py = transformer.transform(ext_coords[:, 0], ext_coords[:, 1])
domain_poly = make_valid(Polygon(np.column_stack((px, py))))

# ------------------------------------------------------------------
# 3c. Ocean = domain - land
# ------------------------------------------------------------------
import shapely
try:
    ocean_geom = domain_poly.difference(merged_land)
except shapely.errors.GEOSException:
    # Fallback: snap to 1m grid to resolve floating-point topology issues
    log("  Topology error in difference; retrying with grid_size=1.0",
        level="WARN")
    ocean_geom = shapely.difference(domain_poly, merged_land, grid_size=1.0)
ocean_geom = make_valid(ocean_geom)

if ocean_geom.geom_type == 'Polygon':
    ocean_polys = [ocean_geom]
else:
    ocean_polys = [g for g in ocean_geom.geoms if g.geom_type == 'Polygon']
log(f"  Ocean regions: {len(ocean_polys)}")

# ------------------------------------------------------------------
# 3d. Create Gmsh entities with boundary classification (from Solomon)
# ------------------------------------------------------------------

def classify_seg(p1_ll, p2_ll, lon0, lat0, lon1, lat1):
    """Classify a boundary segment as open (1-4) or land (5)."""
    tol = 1e-6
    if abs(p1_ll[1] - lat0) < tol and abs(p2_ll[1] - lat0) < tol:
        return 1  # south
    if abs(p1_ll[0] - lon1) < tol and abs(p2_ll[0] - lon1) < tol:
        return 2  # east
    if abs(p1_ll[1] - lat1) < tol and abs(p2_ll[1] - lat1) < tol:
        return 3  # north
    if abs(p1_ll[0] - lon0) < tol and abs(p2_ll[0] - lon0) < tol:
        return 4  # west
    return 5  # land / coastline


land_group_counter = 5
group_to_lines = defaultdict(list)
pt_grid = {}  # spatial hash: (gx,gy) -> [(px, py, tag), ...]


def get_pt(px, py):
    """Add a Gmsh point, reusing any existing point within MESH_SIZE_MIN."""
    gx = int(px // MESH_SIZE_MIN)
    gy = int(py // MESH_SIZE_MIN)
    for dx in range(-1, 2):
        for dy in range(-1, 2):
            cell = (gx + dx, gy + dy)
            if cell in pt_grid:
                for cx, cy, tag in pt_grid[cell]:
                    if (px - cx) ** 2 + (py - cy) ** 2 < MESH_SIZE_MIN ** 2:
                        return tag
    tag = geo.addPoint(px, py, 0, MAX_SIZE)
    pt_grid.setdefault((gx, gy), []).append((px, py, tag))
    return tag


all_surfs = []
log(f"  Adding {len(ocean_polys)} ocean region(s)...")

for poly in ocean_polys:
    if poly.area < (MIN_SIZE ** 2):
        continue
    rings = [poly.exterior] + list(poly.interiors)
    poly_loops = []

    for ring_idx, ring in enumerate(rings):
        coords = np.array(ring.coords)
        lons, lats = transformer_inv.transform(coords[:, 0], coords[:, 1])

        # Snap to domain boundary (same as Solomon)
        new_lons, new_lats = lons.copy(), lats.copy()
        tol_deg = 10.0 / 111320.0
        for k in range(len(lons)):
            if abs(lons[k] - DOMAIN['lon_min']) < tol_deg:
                new_lons[k] = DOMAIN['lon_min']
            elif abs(lons[k] - DOMAIN['lon_max']) < tol_deg:
                new_lons[k] = DOMAIN['lon_max']
            if abs(lats[k] - DOMAIN['lat_min']) < tol_deg:
                new_lats[k] = DOMAIN['lat_min']
            elif abs(lats[k] - DOMAIN['lat_max']) < tol_deg:
                new_lats[k] = DOMAIN['lat_max']

        px, py = transformer.transform(new_lons, new_lats)
        proj_coords = np.column_stack((px, py))
        proj_coords = filter_short_segments(proj_coords, min_len=MESH_SIZE_MIN)
        proj_coords = filter_vertices_min_dist(proj_coords, MESH_SIZE_MIN)
        if len(proj_coords) < 4:
            continue

        flons, flats = transformer_inv.transform(
            proj_coords[:, 0], proj_coords[:, 1])
        pt_tags = [get_pt(cx, cy) for cx, cy in proj_coords[:-1]]
        line_tags = []

        for k in range(len(pt_tags)):
            p1 = pt_tags[k]
            p2 = pt_tags[(k + 1) % len(pt_tags)]
            if p1 == p2:
                continue
            l_tag = geo.addLine(p1, p2)
            line_tags.append(l_tag)
            g = classify_seg(
                (flons[k], flats[k]),
                (flons[k + 1], flats[k + 1]),
                DOMAIN['lon_min'], DOMAIN['lat_min'],
                DOMAIN['lon_max'], DOMAIN['lat_max'],
            )
            if g == 5:
                group_to_lines[land_group_counter].append(l_tag)
            else:
                group_to_lines[g].append(l_tag)

        if len(line_tags) >= 3:
            poly_loops.append(geo.addCurveLoop(line_tags))
            land_group_counter += 1

    if poly_loops:
        all_surfs.append(geo.addPlaneSurface(poly_loops))

geo.synchronize()

for g_id, lines in sorted(group_to_lines.items()):
    if lines:
        gmsh.model.addPhysicalGroup(1, lines, g_id)
gmsh.model.addPhysicalGroup(2, all_surfs, 100)
log(f"  Surfaces: {len(all_surfs)}, "
    f"Physical groups: {len(group_to_lines)}")

# ------------------------------------------------------------------
# 3e. PostView size field (same mechanism as Solomon)
# ------------------------------------------------------------------
view_tag = gmsh.view.add("SizeField")
gmsh_data = np.column_stack(
    (all_sf_pts, np.zeros(len(all_sf_pts)), target_sizes)
).ravel().tolist()
gmsh.view.addListData(view_tag, "SP", len(all_sf_pts), gmsh_data)

field_tag = gmsh.model.mesh.field.add("PostView")
gmsh.model.mesh.field.setNumber(field_tag, "ViewTag", view_tag)
gmsh.model.mesh.field.setAsBackgroundMesh(field_tag)

# Gmsh mesh options (same as Solomon)
gmsh.option.setNumber("Mesh.MeshSizeFromPoints", 0)
gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)
gmsh.option.setNumber("Mesh.CharacteristicLengthExtendFromBoundary", 0)
gmsh.option.setNumber("Mesh.MinimumCurvePoints", 0)
gmsh.option.setNumber("Mesh.CharacteristicLengthMin", MESH_SIZE_MIN)
gmsh.option.setNumber("Mesh.CharacteristicLengthMax", MAX_SIZE)
gmsh.option.setNumber("Mesh.ToleranceInitialDelaunay", 1e-12)

log("Phase 3 Complete.")

# =====================================================================
# PHASE 4: MESH GENERATION (frontal-Delaunay, Algorithm 6)
# =====================================================================
log("PHASE 4: GENERATING MESH (frontal-Delaunay)", level="START")
gmsh.option.setNumber("Mesh.Algorithm", 6)
gmsh.model.mesh.generate(2)

node_tags, node_coords, _ = gmsh.model.mesh.getNodes()
elem_types, elem_tags, elem_nodes_list = gmsh.model.mesh.getElements(dim=2)
total_elements = sum(len(enodes) // 3 for enodes in elem_nodes_list)
log(f"  Nodes: {len(node_tags):,}, Elements: {total_elements:,}")
log(f"Phase 4 Complete. Memory: {get_mem()}")

# =====================================================================
# PHASE 5: BATHYMETRY INTERPOLATION (from M7021 point cloud)
# =====================================================================
log("PHASE 5: INTERPOLATING BATHYMETRY", level="START")

nodes_xyz = node_coords.reshape(-1, 3)
x_nodes, y_nodes = transformer_inv.transform(nodes_xyz[:, 0], nodes_xyz[:, 1])

# Snap to domain boundary (same as Solomon)
for i in range(len(x_nodes)):
    if abs(x_nodes[i] - DOMAIN['lon_min']) < 1e-4:
        x_nodes[i] = DOMAIN['lon_min']
    elif abs(x_nodes[i] - DOMAIN['lon_max']) < 1e-4:
        x_nodes[i] = DOMAIN['lon_max']
    if abs(y_nodes[i] - DOMAIN['lat_min']) < 1e-4:
        y_nodes[i] = DOMAIN['lat_min']
    elif abs(y_nodes[i] - DOMAIN['lat_max']) < 1e-4:
        y_nodes[i] = DOMAIN['lat_max']

log(f"  Mesh nodes: {len(x_nodes):,}")

# Prepare bathymetry source points
bathy_pts = np.column_stack((bp['lon'], bp['lat']))
bathy_depth = bp['depth'].copy()  # positive = ocean (SCHISM convention)

# Subsample if needed (Delaunay of >2M points can be slow/OOM)
MAX_BATHY_PTS = 2_000_000
if len(bathy_pts) > MAX_BATHY_PTS:
    step = len(bathy_pts) // MAX_BATHY_PTS + 1
    bathy_pts = bathy_pts[::step]
    bathy_depth = bathy_depth[::step]
    log(f"  Subsampled bathymetry: {len(bathy_pts):,} points (step={step})")

# Linear interpolation from point cloud to mesh nodes
log("  Interpolating (linear)...")
mesh_lonlat = np.column_stack((x_nodes, y_nodes))
h = griddata(bathy_pts, bathy_depth, mesh_lonlat, method='linear')

# Nearest-neighbour fallback for NaN
nan_mask = np.isnan(h)
if np.any(nan_mask):
    log(f"  Filling {np.sum(nan_mask):,} NaN nodes with nearest-neighbour...")
    h[nan_mask] = griddata(
        bathy_pts, bathy_depth,
        mesh_lonlat[nan_mask], method='nearest')

# Ensure positive depth (minimum 0.1m for numerical stability)
h = np.maximum(h, 0.1)

log(f"  Depth range: {h.min():.2f} - {h.max():.1f} m")
log(f"Phase 5 Complete. Memory: {get_mem()}")

# =====================================================================
# PHASE 6: EXPORT hgrid.gr3 (from Solomon)
# =====================================================================
log("PHASE 6: EXPORTING hgrid.gr3", level="START")

tag_to_idx = {int(tag): i + 1 for i, tag in enumerate(node_tags)}


# ------------------------------------------------------------------
# 6a. Extract boundary chains (same algorithm as Solomon)
# ------------------------------------------------------------------
def extract_chains():
    """Extract open and land boundary chains from physical groups."""
    open_chains, land_chains = [], []
    for dim, tag in sorted(gmsh.model.getPhysicalGroups(dim=1)):
        entities = gmsh.model.getEntitiesForPhysicalGroup(dim, tag)
        edges = []
        for e in entities:
            types_e, etags_e, enodes_e = gmsh.model.mesh.getElements(
                dim=1, tag=e)
            for i, t in enumerate(types_e):
                if t == 1:  # 2-node line element
                    for k in range(0, len(enodes_e[i]), 2):
                        edges.append(
                            (int(enodes_e[i][k]), int(enodes_e[i][k + 1])))
        if not edges:
            continue

        # Build adjacency and extract ordered chains
        adj = defaultdict(list)
        for n1, n2 in edges:
            adj[n1].append(n2)
            adj[n2].append(n1)

        visited = set()
        for start_node in list(adj.keys()):
            if start_node in visited:
                continue
            # Find connected component
            component = []
            q = [start_node]
            c_vis = {start_node}
            while q:
                u = q.pop()
                component.append(u)
                for v in adj[u]:
                    if v not in c_vis:
                        c_vis.add(v)
                        q.append(v)

            # Start from an endpoint (degree 1) if one exists
            curr_start = component[0]
            for n in component:
                if len(adj[n]) == 1:
                    curr_start = n
                    break

            # Walk the chain
            chain = [curr_start]
            visited.add(curr_start)
            while True:
                p = chain[-2] if len(chain) > 1 else None
                nxt = [n for n in adj[chain[-1]]
                       if n != p and n not in visited]
                if not nxt:
                    break
                chain.append(nxt[0])
                visited.add(nxt[0])

            idx_chain = [tag_to_idx[n] for n in chain]
            if tag <= 4:
                open_chains.append(idx_chain)
            else:
                land_chains.append(idx_chain)

    return open_chains, land_chains


open_segs, land_segs = extract_chains()
log(f"  Open boundaries: {len(open_segs)} segments, "
    f"{sum(len(s) for s in open_segs)} nodes")
log(f"  Land boundaries: {len(land_segs)} segments, "
    f"{sum(len(s) for s in land_segs)} nodes")

# ------------------------------------------------------------------
# 6b. Clamp land boundary node depths (same as Solomon)
# ------------------------------------------------------------------
island_node_set = set()
for seg in land_segs:
    island_node_set.update(seg)
for node_idx in island_node_set:
    i = node_idx - 1
    if h[i] > 0.5:
        h[i] = 0.5

# ------------------------------------------------------------------
# 6c. Reef depth clamping (min 0.2m to prevent drying on reef flats)
# ------------------------------------------------------------------
if reef_gdf is not None and len(reef_gdf) > 0:
    from shapely.prepared import prep
    reef_union = unary_union(reef_gdf.geometry.tolist())
    prepared_reef = prep(reef_union)
    reef_count = 0
    for i in range(len(x_nodes)):
        pt = Point(x_nodes[i], y_nodes[i])
        if prepared_reef.contains(pt):
            if h[i] < 0.2:
                h[i] = 0.2
                reef_count += 1
    log(f"  Reef nodes clamped to min 0.2m: {reef_count}")

# ------------------------------------------------------------------
# 6d. Write hgrid.gr3 (SCHISM format, from Solomon)
# ------------------------------------------------------------------
log(f"  Writing: {len(x_nodes):,} nodes, {total_elements:,} elements")

with open(output_hgrid, 'w') as f:
    f.write("Ishigaki Island SCHISM Mesh (Phase 3)\n")
    f.write(f"{total_elements} {len(x_nodes)}\n")
    for i in range(len(x_nodes)):
        f.write(f"{i + 1} {x_nodes[i]:.12e} {y_nodes[i]:.12e} "
                f"{h[i]:.12e}\n")
    el_count = 1
    for enodes in elem_nodes_list:
        for i in range(len(enodes) // 3):
            n1, n2, n3 = enodes[3 * i:3 * i + 3]
            idx1 = tag_to_idx[int(n1)]
            idx2 = tag_to_idx[int(n2)]
            idx3 = tag_to_idx[int(n3)]
            # Ensure CCW winding (SCHISM requirement)
            x1, y1 = x_nodes[idx1 - 1], y_nodes[idx1 - 1]
            x2, y2 = x_nodes[idx2 - 1], y_nodes[idx2 - 1]
            x3, y3 = x_nodes[idx3 - 1], y_nodes[idx3 - 1]
            area2 = (x2 - x1) * (y3 - y1) - (x3 - x1) * (y2 - y1)
            if area2 < 0:
                idx2, idx3 = idx3, idx2
            f.write(f"{el_count} 3 {idx1} {idx2} {idx3}\n")
            el_count += 1
    # Open boundaries
    f.write(f"{len(open_segs)} = Number of open boundaries\n")
    f.write(f"{sum(len(s) for s in open_segs)} = Total open boundary "
            f"nodes\n")
    for i, s in enumerate(open_segs):
        f.write(f"{len(s)} 0 = Open boundary {i + 1}\n")
        for n in s:
            f.write(f"{n}\n")
    # Land boundaries
    f.write(f"{len(land_segs)} = Number of land boundaries\n")
    f.write(f"{sum(len(s) for s in land_segs)} = Total land boundary "
            f"nodes\n")
    for i, s in enumerate(land_segs):
        f.write(f"{len(s)} 0 = Land boundary {i + 1}\n")
        for n in s:
            f.write(f"{n}\n")

gmsh.finalize()

file_size_mb = os.path.getsize(output_hgrid) / 1e6
log(f"  Saved to: {output_hgrid}")
log(f"  File size: {file_size_mb:.1f} MB")
log("")
log("=" * 60)
log("MESH GENERATION COMPLETE")
log("=" * 60)
log(f"  Nodes: {len(x_nodes):,}")
log(f"  Elements: {total_elements:,}")
log(f"  Open boundaries: {len(open_segs)}")
log(f"  Land boundaries: {len(land_segs)}")
log(f"  Depth range: {h.min():.2f} - {h.max():.1f} m")
