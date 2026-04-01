#!/usr/bin/env python3
"""
Standalone Depth Assignment for existing SCHISM hgrid.gr3.

Reads hgrid.gr3 (Phase 3) and M7021 point cloud (Phase 1), then
interpolates depth to all nodes using griddata (linear + nearest fallback).
This allows for depth refinement on a manually adjusted mesh without
rerunning the full Gmsh generation.

Input:
  hgrid.gr3                                   (Existing mesh)
  ../bathymetry/input_data/ishigaki_bathymetry_points.pkl  (Phase 1)
Output:
  hgrid.gr3  (Updated with new depths)
"""

import os
import sys
import numpy as np
import pickle
from scipy.interpolate import griddata

# =====================================================================
# CONFIGURATION
# =====================================================================
base_path = os.path.dirname(os.path.abspath(__file__))
hgrid_path = os.path.join(base_path, 'hgrid.gr3')
bathy_path = os.path.join(os.path.dirname(base_path), 'bathymetry', 'input_data', 'ishigaki_bathymetry_points.pkl')

def assign_depth():
    print("=" * 60)
    print("SCHISM Depth Assignment — Ishigaki Island")
    print("=" * 60)
    print(f"hgrid: {hgrid_path}")
    print(f"Bathy: {bathy_path}")
    print()

    if not os.path.exists(hgrid_path):
        print(f"ERROR: {hgrid_path} not found.")
        sys.exit(1)
        
    if not os.path.exists(bathy_path):
        print(f"ERROR: {bathy_path} not found. Run extract_bathymetry_points.py first.")
        sys.exit(1)

    # ------------------------------------------------------------------
    # 1. Load Bathymetry Point Cloud
    # ------------------------------------------------------------------
    print("Loading bathymetry point cloud...")
    with open(bathy_path, 'rb') as f:
        bp = pickle.load(f)
    
    bathy_pts = np.column_stack((bp['lon'], bp['lat']))
    bathy_depth = bp['depth']  # positive = ocean
    print(f"  Source: {len(bathy_pts):,} points, depth {bathy_depth.min():.0f}-{bathy_depth.max():.0f} m")

    # ------------------------------------------------------------------
    # 2. Load Mesh (hgrid.gr3)
    # ------------------------------------------------------------------
    print("Loading hgrid.gr3...")
    with open(hgrid_path, 'r') as f:
        header = f.readline().strip()
        ne, np_nodes = map(int, f.readline().split())
        
        nodes_id = []
        nodes_x = []
        nodes_y = []
        nodes_z_old = []
        for i in range(np_nodes):
            line = f.readline().split()
            nodes_id.append(int(line[0]))
            nodes_x.append(float(line[1]))
            nodes_y.append(float(line[2]))
            nodes_z_old.append(float(line[3]))
            
        rest_of_file = f.readlines()

    print(f"  Nodes: {np_nodes:,}, Elements: {ne:,}")
    print()

    # ------------------------------------------------------------------
    # 3. Interpolation
    # ------------------------------------------------------------------
    print("Interpolating depths (linear + nearest fallback)...")
    mesh_lonlat = np.column_stack((nodes_x, nodes_y))
    
    # Subsample if source is too large (scipy griddata can be slow)
    MAX_PTS = 2_000_000
    if len(bathy_pts) > MAX_PTS:
        step = len(bathy_pts) // MAX_PTS + 1
        source_pts = bathy_pts[::step]
        source_depth = bathy_depth[::step]
        print(f"  Subsampled bathymetry: {len(source_pts):,} points (step={step})")
    else:
        source_pts = bathy_pts
        source_depth = bathy_depth

    # Linear
    h = griddata(source_pts, source_depth, mesh_lonlat, method='linear')

    # Nearest fallback
    nan_mask = np.isnan(h)
    if np.any(nan_mask):
        print(f"  Filling {np.sum(nan_mask):,} NaN nodes with nearest-neighbour...")
        h[nan_mask] = griddata(source_pts, source_depth, mesh_lonlat[nan_mask], method='nearest')

    # Ensure positive depth (minimum 0.1m for numerical stability)
    h = np.maximum(h, 0.1)
    
    # Optional: Keep old depth if hgrid was manually edited (can be added with logic)
    print(f"  New depth range: {h.min():.2f} - {h.max():.2f} m")
    print()

    # ------------------------------------------------------------------
    # 4. Save hgrid.gr3
    # ------------------------------------------------------------------
    print(f"Writing updated {hgrid_path}...")
    with open(hgrid_path, 'w') as f:
        f.write(f"{header}
")
        f.write(f"{ne} {np_nodes}
")
        for i in range(np_nodes):
            f.write(f"{nodes_id[i]} {nodes_x[i]:.12e} {nodes_y[i]:.12e} {h[i]:.12e}
")
        f.writelines(rest_of_file)

    print()
    print("=" * 60)
    print("DEPTH ASSIGNMENT COMPLETE")
    print("=" * 60)

if __name__ == "__main__":
    assign_depth()
