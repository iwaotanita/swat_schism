#!/usr/bin/env python3
"""
Phase 4: Generate SCHISM Auxiliary Files for Ishigaki Island.

Reads hgrid.gr3 (Phase 3) and feature polygons (Phase 2), then generates
all required .gr3, .ic, and .prop files for SCHISM configuration.
"""

import os
import sys
import numpy as np
import pickle
from shapely.geometry import Point, Polygon, MultiPolygon
from shapely.prepared import prep
from shapely.ops import unary_union

# =====================================================================
# CONFIGURATION
# =====================================================================
base_path = os.path.dirname(os.path.abspath(__file__))
mesh_dir = os.path.join(os.path.dirname(base_path), 'mesh')
input_data_dir = os.path.join(os.path.dirname(base_path), 'bathymetry', 'input_data')

hgrid_path = os.path.join(mesh_dir, 'hgrid.gr3')
reef_path = os.path.join(input_data_dir, 'ishigaki_reef.pkl')
mangrove_path = os.path.join(input_data_dir, 'ishigaki_mangrove.pkl')

MANNING_DEEP = 0.022
MANNING_SHALLOW = 0.030
MANNING_REEF = 0.050
MANNING_MANGROVE = 0.150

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
    print(f"ERROR: {hgrid_path} not found.")
    sys.exit(1)

with open(hgrid_path, 'r', encoding='utf-8') as f:
    header = f.readline().strip()
    line2 = f.readline().split()
    ne, np_nodes = int(line2[0]), int(line2[1])
    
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
    
    element_lines = f.readlines() # Read the rest (elements + boundaries)

nodes_x = np.array(nodes_x)
nodes_y = np.array(nodes_y)
nodes_z = np.array(nodes_z)

print(f"  Nodes: {np_nodes:,}, Elements: {ne:,}")

# =====================================================================
# LOAD FEATURES
# =====================================================================
print("Loading feature polygons for Manning's n...")
reef_poly = None
if os.path.exists(reef_path):
    with open(reef_path, 'rb') as f:
        gdf = pickle.load(f)
    reef_poly = prep(unary_union(gdf.geometry))

mangrove_poly = None
if os.path.exists(mangrove_path):
    with open(mangrove_path, 'rb') as f:
        gdf = pickle.load(f)
    mangrove_poly = prep(unary_union(gdf.geometry))

# =====================================================================
# MANNING'S N
# =====================================================================
print("Generating manning.gr3...")
manning = np.full(np_nodes, MANNING_DEEP)
manning[nodes_z <= 50.0] = MANNING_SHALLOW

# Faster point-in-polygon would be nice, but this is okay for 600k nodes
for i in range(np_nodes):
    pt = Point(nodes_x[i], nodes_y[i])
    if mangrove_poly and mangrove_poly.contains(pt):
        manning[i] = MANNING_MANGROVE
    elif reef_poly and reef_poly.contains(pt):
        manning[i] = MANNING_REEF

# =====================================================================
# WRITE FILES
# =====================================================================
def write_gr3(filename, values, description):
    print(f"Writing {filename}...")
    path = os.path.join(base_path, filename)
    with open(path, 'w', encoding='utf-8') as f:
        f.write(f"{description}\n")
        f.write(f"{ne} {np_nodes}\n")
        for i in range(np_nodes):
            f.write(f"{nodes_id[i]} {nodes_x[i]:.12e} {nodes_y[i]:.12e} {values[i]:.12e}\n")
        f.writelines(element_lines)

# Generate Manning
write_gr3('manning.gr3', manning, "Manning n for Ishigaki Island")

# Generate Others
for filename, val in OUT_FILES.items():
    write_gr3(filename, np.full(np_nodes, val), filename)

# tvd.prop
print("Writing tvd.prop...")
with open(os.path.join(base_path, 'tvd.prop'), 'w', encoding='utf-8') as f:
    for i in range(ne):
        f.write(f"{i + 1} 1\n")

print("\nCOMPLETE")
