#!/usr/bin/env python3
"""
Phase 4: Generate SCHISM Auxiliary Files for Ishigaki Island.

Reads hgrid.gr3 (Phase 3) and feature polygons (Phase 2), then generates
all required .gr3, .ic, and .prop files for SCHISM configuration:
- albedo.gr3, diffmax.gr3, diffmin.gr3, watertype.gr3, windrot_geo2proj.gr3
- manning.gr3 (spatially variable: reef=0.05, mangrove=0.15, deep=0.022)
- tvd.prop (TVD for all elements)
- salt.ic (35.0 PSU), temp.ic (25.0 C)
- GEN_1.ic, GEN_2.ic, GEN_3.ic (0.0 for initial pesticide)

Input:
  ../mesh/hgrid.gr3                           (Phase 3)
  ../bathymetry/input_data/ishigaki_reef.pkl      (Phase 2)
  ../bathymetry/input_data/ishigaki_mangrove.pkl  (Phase 2)
Output:
  Multiple .gr3, .ic, .prop files in the current directory.
"""

import os
import sys
import numpy as np
import pickle
import pandas as pd
from shapely.geometry import Point, Polygon, MultiPolygon
from shapely.prepared import prep
from shapely.ops import unary_union
from datetime import datetime

# =====================================================================
# CONFIGURATION
# =====================================================================
base_path = os.path.dirname(os.path.abspath(__file__))
mesh_dir = os.path.join(os.path.dirname(base_path), 'mesh')
input_data_dir = os.path.join(os.path.dirname(base_path), 'bathymetry', 'input_data')

hgrid_path = os.path.join(mesh_dir, 'hgrid.gr3')
reef_path = os.path.join(input_data_dir, 'ishigaki_reef.pkl')
mangrove_path = os.path.join(input_data_dir, 'ishigaki_mangrove.pkl')

# Manning's n rationale (from model_design.md)
# Zone                     | n      | Literature
# -------------------------|--------|---------------------
# Reef (h<=50m in reef p)  | 0.050  | Storlazzi et al. 2011
# Mangrove areas           | 0.150  | Mazda et al. 1997
# Non-reef shallow (h<=50m)| 0.030  | Soulsby 1997
# Deep (h>50m)             | 0.022  | Chow 1959

MANNING_DEEP = 0.022
MANNING_SHALLOW = 0.030
MANNING_REEF = 0.050
MANNING_MANGROVE = 0.150

# Output files
OUT_FILES = {
    'albedo.gr3': 0.06,
    'diffmax.gr3': 1.0,
    'diffmin.gr3': 1e-6,
    'watertype.gr3': 1.0,
    'windrot_geo2proj.gr3': 0.0,
    'salt.ic': 35.0,
    'temp.ic': 25.0,
    'GEN_1.ic': 0.0,
    'GEN_2.ic': 0.0,
    'GEN_3.ic': 0.0,
}

print("=" * 60)
print("SCHISM Auxiliary File Generator — Ishigaki Island")
print("=" * 60)
print(f"hgrid: {hgrid_path}")
print()

# =====================================================================
# LOAD MESH (hgrid.gr3)
# =====================================================================
print("Loading hgrid.gr3...")
if not os.path.exists(hgrid_path):
    print(f"ERROR: {hgrid_path} not found. Run generate_mesh_ishigaki.py first.")
    sys.exit(1)

with open(hgrid_path, 'r') as f:
    header = f.readline().strip()
    ne, np_nodes = map(int, f.readline().split())
    
    nodes_id = []
    nodes_x = []
    nodes_y = []
    nodes_z = []
    for i in range(np_nodes):
        line = f.readline().split()
        nodes_id.append(int(line[0]))
        nodes_x.append(float(line[1]))
        nodes_y.append(float(line[2]))
        nodes_z.append(float(line[3]))
    
    elements_id = []
    elements_nodes = []
    for i in range(ne):
        line = f.readline().split()
        elements_id.append(int(line[0]))
        # Assuming all triangles (3 nodes)
        elements_nodes.append([int(x) for x in line[2:5]])

nodes_x = np.array(nodes_x)
nodes_y = np.array(nodes_y)
nodes_z = np.array(nodes_z)

print(f"  Nodes: {np_nodes:,}, Elements: {ne:,}")
print(f"  Depth range: {nodes_z.min():.2f} - {nodes_z.max():.2f} m")
print()

# =====================================================================
# LOAD FEATURES (Reef, Mangrove)
# =====================================================================
print("Loading feature polygons for Manning's n...")

reef_poly = None
if os.path.exists(reef_path):
    with open(reef_path, 'rb') as f:
        gdf = pickle.load(f)
    reef_poly = prep(unary_union(gdf.geometry))
    print(f"  Reef: {len(gdf)} features loaded.")
else:
    print("  Reef: No data found.")

mangrove_poly = None
if os.path.exists(mangrove_path):
    with open(mangrove_path, 'rb') as f:
        gdf = pickle.load(f)
    mangrove_poly = prep(unary_union(gdf.geometry))
    print(f"  Mangrove: {len(gdf)} features loaded.")
else:
    print("  Mangrove: No data found.")
print()

# =====================================================================
# GENERATE MANNING'S N (Spatially Variable)
# =====================================================================
print("Generating manning.gr3...")
manning = np.full(np_nodes, MANNING_DEEP)

# Base depth-dependent manning
manning[nodes_z <= 50.0] = MANNING_SHALLOW

# Feature-dependent manning
reef_count = 0
mangrove_count = 0

for i in range(np_nodes):
    pt = Point(nodes_x[i], nodes_y[i])
    
    # Priority: Mangrove > Reef > Depth-based
    is_mangrove = False
    if mangrove_poly and mangrove_poly.contains(pt):
        manning[i] = MANNING_MANGROVE
        mangrove_count += 1
        is_mangrove = True
        
    if not is_mangrove and reef_poly and reef_poly.contains(pt):
        manning[i] = MANNING_REEF
        reef_count += 1

print(f"  Mangrove nodes: {mangrove_count}")
print(f"  Reef nodes:     {reef_count}")
print(f"  Non-reef shallow: {np.sum(nodes_z <= 50.0) - reef_count - mangrove_count}")
print(f"  Deep ocean:     {np.sum(nodes_z > 50.0)}")
print()

# =====================================================================
# WRITE .GR3 FILES
# =====================================================================

def write_gr3(filename, values, description):
    print(f"Writing {filename}...")
    path = os.path.join(base_path, filename)
    with open(path, 'w') as f:
        f.write(f"{description}
")
        f.write(f"{ne} {np_nodes}
")
        for i in range(np_nodes):
            f.write(f"{nodes_id[i]} {nodes_x[i]:.12e} {nodes_y[i]:.12e} {values[i]:.12e}
")
        el_count = 1
        for enodes in elements_nodes:
            f.write(f"{el_count} 3 {enodes[0]} {enodes[1]} {enodes[2]}
")
            el_count += 1
    return path

# Write manning.gr3
write_gr3('manning.gr3', manning, "Manning's n for Ishigaki Island")

# Write uniform .gr3 files
for filename, val in OUT_FILES.items():
    if filename.endswith('.gr3') or filename.endswith('.ic'):
        write_gr3(filename, np.full(np_nodes, val), f"{filename} for Ishigaki Island")

# =====================================================================
# WRITE TVD.PROP (Element-based)
# =====================================================================
print("Writing tvd.prop...")
tvd_path = os.path.join(base_path, 'tvd.prop')
with open(tvd_path, 'w') as f:
    for i in range(ne):
        f.write(f"{i + 1} 1
")  # 1 = TVD enabled for this element

print()
print("=" * 60)
print("AUXILIARY FILE GENERATION COMPLETE")
print("=" * 60)
print(f"Total files generated: {len(OUT_FILES) + 2}")
print(f"Location: {base_path}")
