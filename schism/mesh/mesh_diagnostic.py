#!/usr/bin/env python3
"""
Fast & Detailed Mesh Diagnostic for SCHISM.

Uses vectorized math (NumPy) to analyze 1.3M elements in seconds, 
then generates a detailed report for only the critical elements.
"""

import os
import sys
import numpy as np

# =====================================================================
# CONFIGURATION
# =====================================================================
base_path = os.path.dirname(os.path.abspath(__file__))
hgrid_path = os.path.join(base_path, 'hgrid.gr3')
report_path = os.path.join(base_path, 'critical_mesh_issues.txt')

# Thresholds
DX_CRITICAL = 1.0     # Meters
ANGLE_CRITICAL = 15.0 # Degrees

def run_diagnostic():
    print("=" * 60)
    print("Hybrid Mesh Diagnostic — Ishigaki Island")
    print("=" * 60)
    
    if not os.path.exists(hgrid_path):
        print(f"ERROR: {hgrid_path} not found.")
        return

    # 1. LOAD MESH (NumPy for speed)
    print("Loading hgrid.gr3...")
    with open(hgrid_path, 'r') as f:
        f.readline()
        line2 = f.readline().split()
        ne, nn = int(line2[0]), int(line2[1])
        
        nodes_xyz = np.zeros((nn, 3))
        for i in range(nn):
            line = f.readline().split()
            nodes_xyz[i] = [float(line[1]), float(line[2]), float(line[3])]
            
        elements = np.zeros((ne, 3), dtype=int)
        for i in range(ne):
            line = f.readline().split()
            elements[i] = [int(x) - 1 for x in line[2:5]]

    print(f"  Nodes: {nn:,}, Elements: {ne:,}")

    # 2. VECTORIZED GEOMETRY
    print("Analyzing geometry (vectorized)...")
    lat_avg = np.radians(np.mean(nodes_xyz[:, 1]))
    lon_avg = np.mean(nodes_xyz[:, 0])
    kx = 111320.0 * np.cos(lat_avg)
    ky = 111000.0
    
    # Project all nodes to meters
    coords_m = np.zeros((nn, 2))
    coords_m[:, 0] = (nodes_xyz[:, 0] - lon_avg) * kx
    coords_m[:, 1] = (nodes_xyz[:, 1] - np.mean(nodes_xyz[:, 1])) * ky
    
    # Vertices for all triangles
    P1, P2, P3 = coords_m[elements[:, 0]], coords_m[elements[:, 1]], coords_m[elements[:, 2]]
    
    # Edge Lengths
    L1 = np.linalg.norm(P2 - P1, axis=1)
    L2 = np.linalg.norm(P3 - P2, axis=1)
    L3 = np.linalg.norm(P1 - P3, axis=1)
    min_L = np.minimum(L1, np.minimum(L2, L3))
    
    # Angles
    def get_angle(v1, v2):
        dot = np.sum(v1 * v2, axis=1)
        norms = np.linalg.norm(v1, axis=1) * np.linalg.norm(v2, axis=1)
        return np.degrees(np.arccos(np.clip(dot / (norms + 1e-12), -1.0, 1.0)))

    A1 = get_angle(P2 - P1, P3 - P1)
    A2 = get_angle(P1 - P2, P3 - P2)
    A3 = get_angle(P1 - P3, P2 - P3)
    min_A = np.minimum(A1, np.minimum(A2, A3))

    # 3. FILTER CRITICAL INDICES
    crit_idx = np.where((min_L < DX_CRITICAL) | (min_A < ANGLE_CRITICAL))[0]
    
    # 4. GENERATE DETAILED REPORT (Only for filtered indices)
    print(f"Generating report for {len(crit_idx):,} critical elements...")
    with open(report_path, 'w') as f_out:
        f_out.write(f"CRITICAL MESH ISSUES: {len(crit_idx)} elements found\n")
        f_out.write("ID, MinEdge(m), MinAngle(deg), CentroidLon, CentroidLat\n")
        
        for i, idx in enumerate(crit_idx):
            el_id = idx + 1
            el_nodes = elements[idx]
            lon_c = np.mean(nodes_xyz[el_nodes, 0])
            lat_c = np.mean(nodes_xyz[el_nodes, 1])
            
            f_out.write(f"{el_id}, {min_L[idx]:.3f}, {min_A[idx]:.2f}, {lon_c:.6f}, {lat_c:.6f}\n")
            
            # Print a few to console for validation
            if i < 10:
                print(f"  ID {el_id:7d} | Edge: {min_L[idx]:.3f}m | Angle: {min_A[idx]:5.2f}° | @ {lon_c:.5f}, {lat_c:.5f}")

    print(f"\nAnalysis Complete.")
    print(f"Min Edge:  {np.min(min_L):.3f} m")
    print(f"Min Angle: {np.min(min_A):.2f} deg")
    print(f"Report:    {report_path}")
    print("=" * 60)

if __name__ == "__main__":
    run_diagnostic()
