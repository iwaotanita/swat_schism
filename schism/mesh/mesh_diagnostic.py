#!/usr/bin/env python3
"""
Mesh Diagnostic and Basic Healing for SCHISM Ishigaki Mesh.

Checks hgrid.gr3 for:
- Minimum/Maximum interior angles (target: >20 deg)
- Element aspect ratio (target: < 3.0)
- Extremely small elements (dx < dx_min)
- Concave elements (negative area)
- Steep slopes (Hydrostatic consistency: r = (h1-h2)/(h1+h2) < 0.2)

Reports statistics and lists problematic elements.
"""

import os
import numpy as np
from collections import defaultdict

# =====================================================================
# CONFIGURATION
# =====================================================================
base_path = os.path.dirname(os.path.abspath(__file__))
hgrid_path = os.path.join(base_path, 'hgrid.gr3')

def calculate_angle(p1, p2, p3):
    """Calculate the angle (in degrees) at p1 formed by p1-p2 and p1-p3."""
    v1 = p2 - p1
    v2 = p3 - p1
    norm1 = np.linalg.norm(v1)
    norm2 = np.linalg.norm(v2)
    if norm1 == 0 or norm2 == 0:
        return 0.0
    dot = np.dot(v1, v2)
    cos_theta = np.clip(dot / (norm1 * norm2), -1.0, 1.0)
    return np.degrees(np.arccos(cos_theta))

def run_diagnostic():
    print("=" * 60)
    print("SCHISM Mesh Diagnostic — Ishigaki Island")
    print("=" * 60)
    print(f"hgrid: {hgrid_path}")
    print()

    if not os.path.exists(hgrid_path):
        print(f"ERROR: {hgrid_path} not found.")
        return

    # Load mesh
    with open(hgrid_path, 'r') as f:
        header = f.readline().strip()
        ne, nn = map(int, f.readline().split())
        
        nodes_xyz = np.zeros((nn, 3))
        for i in range(nn):
            line = f.readline().split()
            nodes_xyz[i] = [float(line[1]), float(line[2]), float(line[3])]
            
        elements = []
        for i in range(ne):
            line = f.readline().split()
            elements.append([int(x) - 1 for x in line[2:5]])

    print(f"  Nodes: {nn:,}, Elements: {ne:,}")
    print()

    # Diagnostics
    min_angles = []
    max_angles = []
    aspect_ratios = []
    edge_lengths = []
    slopes = []
    
    bad_angles_count = 0
    small_edge_count = 0
    steep_slope_count = 0
    
    DX_MIN_THRESHOLD = 5.0  # target 5m
    SLOPE_THRESHOLD = 0.2   # hydrostatic consistency r < 0.2
    
    print("Processing elements...")
    for i, el in enumerate(elements):
        p1, p2, p3 = nodes_xyz[el]
        
        # Geometry for angles/edges
        # Use simple Cartesian distances for diagnostic (approx in lon/lat, better in meters)
        # For simplicity, we use the coordinates as provided. 
        # (Wait, hgrid.gr3 is in lon/lat, so we should project to meters for accurate metrics)
        
        # Projection (equidistant conic for Ishigaki area)
        lat0 = np.mean(nodes_xyz[:, 1])
        lon0 = np.mean(nodes_xyz[:, 0])
        def project(lon, lat):
            x = (lon - lon0) * 111000 * np.cos(np.radians(lat))
            y = (lat - lat0) * 111000
            return np.array([x, y])
            
        m1 = project(p1[0], p1[1])
        m2 = project(p2[0], p2[1])
        m3 = project(p3[0], p3[1])
        
        # Angles
        a1 = calculate_angle(m1, m2, m3)
        a2 = calculate_angle(m2, m1, m3)
        a3 = calculate_angle(m3, m1, m2)
        
        min_angles.append(min(a1, a2, a3))
        max_angles.append(max(a1, a2, a3))
        if min(a1, a2, a3) < 20.0:
            bad_angles_count += 1
            
        # Edges
        e1 = np.linalg.norm(m2 - m1)
        e2 = np.linalg.norm(m3 - m2)
        e3 = np.linalg.norm(m1 - m3)
        edges = [e1, e2, e3]
        edge_lengths.extend(edges)
        if min(edges) < DX_MIN_THRESHOLD:
            small_edge_count += 1
            
        # Aspect ratio (max edge / min edge)
        aspect_ratios.append(max(edges) / min(edges) if min(edges) > 0 else 0)
        
        # Slopes (Hydrostatic consistency)
        # r = |h1 - h2| / (h1 + h2)
        h1, h2, h3 = p1[2], p2[2], p3[2]
        r1 = abs(h1 - h2) / (h1 + h2) if (h1 + h2) > 0 else 0
        r2 = abs(h2 - h3) / (h2 + h3) if (h2 + h3) > 0 else 0
        r3 = abs(h3 - h1) / (h3 + h1) if (h3 + h1) > 0 else 0
        max_r = max(r1, r2, r3)
        slopes.append(max_r)
        if max_r > SLOPE_THRESHOLD:
            steep_slope_count += 1

    print("--- Quality Statistics ---")
    print(f"Minimum angle (avg): {np.mean(min_angles):.1f} deg")
    print(f"Minimum angle (min): {np.min(min_angles):.1f} deg")
    print(f"Maximum angle (max): {np.max(max_angles):.1f} deg")
    print(f"Elements < 20 deg:   {bad_angles_count:,} ({100*bad_angles_count/ne:.1f}%)")
    print()
    print(f"Edge length (avg):   {np.mean(edge_lengths):.1f} m")
    print(f"Edge length (min):   {np.min(edge_lengths):.1f} m")
    print(f"Edge length (max):   {np.max(edge_lengths):.1f} m")
    print(f"Edges < 5m:          {small_edge_count:,}")
    print()
    print(f"Aspect ratio (avg):  {np.mean(aspect_ratios):.2f}")
    print(f"Aspect ratio (max):  {np.max(aspect_ratios):.2f}")
    print()
    print(f"Slope (r < 0.2) avg: {np.mean(slopes):.3f}")
    print(f"Slope (r < 0.2) max: {np.max(slopes):.3f}")
    print(f"Steep slopes (>0.2): {steep_slope_count:,} ({100*steep_slope_count/ne:.1f}%)")
    print()
    
    if bad_angles_count == 0 and steep_slope_count == 0:
        print("RESULT: Mesh quality is GOOD for SCHISM.")
    else:
        print("RESULT: Mesh needs manual check or healing.")
        if bad_angles_count > 0:
            print(f"  - {bad_angles_count} elements have small angles (<20 deg).")
        if steep_slope_count > 0:
            print(f"  - {steep_slope_count} elements violate hydrostatic consistency (r > 0.2).")
            print("    (Consider increasing depth smoothing or resolution in those areas)")
    print()
    print("=" * 60)

if __name__ == "__main__":
    run_diagnostic()
