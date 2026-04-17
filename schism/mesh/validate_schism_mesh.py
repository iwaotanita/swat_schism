#!/usr/bin/env python3
"""
SCHISM Mesh Comprehensive Validation Script.

Adapted from Solomon Islands validate_schism_mesh.py.
Checks: topology (CCW winding), depths, boundary continuity,
plus element quality (angles, edge lengths).
"""

import sys
import os
import numpy as np
from collections import defaultdict


def parse_hgrid(filepath):
    print(f"Parsing {filepath}...")
    try:
        with open(filepath, 'r') as f:
            header = f.readline().strip()
            line = f.readline().split()
            if not line:
                return None
            n_elems = int(line[0])
            n_nodes = int(line[1])

            x = np.zeros(n_nodes)
            y = np.zeros(n_nodes)
            h = np.zeros(n_nodes)
            for i in range(n_nodes):
                parts = f.readline().split()
                x[i] = float(parts[1])
                y[i] = float(parts[2])
                h[i] = float(parts[3])

            elements = np.zeros((n_elems, 3), dtype=int)
            for i in range(n_elems):
                parts = f.readline().split()
                elements[i, 0] = int(parts[2])
                elements[i, 1] = int(parts[3])
                elements[i, 2] = int(parts[4])

            open_segments = []
            land_segments = []

            line = f.readline()
            if line and "=" in line:
                n_open_bnd = int(line.split("=")[0].strip())
                f.readline()  # total nodes
                for i in range(n_open_bnd):
                    line = f.readline()
                    n_seg_nodes = int(line.split()[0])
                    seg = [int(f.readline().strip()) for _ in range(n_seg_nodes)]
                    open_segments.append(seg)

                line = f.readline()
                if line and "=" in line:
                    n_land_bnd = int(line.split("=")[0].strip())
                    f.readline()  # total nodes
                    for i in range(n_land_bnd):
                        line = f.readline()
                        n_seg_nodes = int(line.split()[0])
                        seg = [int(f.readline().strip()) for _ in range(n_seg_nodes)]
                        land_segments.append(seg)
    except Exception as e:
        print(f"Error parsing file: {e}")
        import traceback
        traceback.print_exc()
        return None

    return {
        'header': header, 'n_nodes': n_nodes, 'n_elems': n_elems,
        'x': x, 'y': y, 'h': h, 'elements': elements,
        'open_segments': open_segments, 'land_segments': land_segments,
    }


def check_topology(data):
    print("\n--- CHECK: TOPOLOGY ---")
    x, y, elements = data['x'], data['y'], data['elements']
    i1, i2, i3 = elements[:, 0] - 1, elements[:, 1] - 1, elements[:, 2] - 1
    area = 0.5 * ((x[i2] - x[i1]) * (y[i3] - y[i1]) - (x[i3] - x[i1]) * (y[i2] - y[i1]))
    neg_area = np.sum(area <= 0)
    if neg_area > 0:
        print(f"  FAILED: {neg_area} elements have non-positive area (Winding error).")
        return False
    print(f"  PASSED: All {data['n_elems']} elements are CCW and have positive area.")
    return True


def check_depths(data):
    print("\n--- CHECK: DEPTHS ---")
    h = data['h']
    nans = np.isnan(h).sum()
    zeros = np.sum(h <= 0)
    if nans > 0:
        print(f"  FAILED: {nans} NaN values found.")
        return False
    if zeros > 0:
        print(f"  WARNING: {zeros} nodes have zero or negative depth.")
    else:
        print("  PASSED: No NaNs or non-positive depths found.")
    print(f"  Depth range: {h.min():.2f} - {h.max():.1f} m")
    return True


def check_boundaries(data):
    print("\n--- CHECK: BOUNDARIES ---")
    if not data['open_segments']:
        print("  FAILED: No open boundaries found.")
        return False

    all_edges = set()
    for e in data['elements']:
        for a, b in [(e[0], e[1]), (e[1], e[2]), (e[2], e[0])]:
            all_edges.add((min(a, b), max(a, b)))

    for btype, segments in [('Open', data['open_segments']),
                            ('Land', data['land_segments'])]:
        for i, seg in enumerate(segments):
            for j in range(len(seg) - 1):
                edge = (min(seg[j], seg[j + 1]), max(seg[j], seg[j + 1]))
                if edge not in all_edges:
                    print(f"  FAILED: {btype} Boundary {i + 1} has a gap "
                          f"at node {seg[j]}-{seg[j + 1]}")
                    return False

    n_open = len(data['open_segments'])
    n_land = len(data['land_segments'])
    n_open_nodes = sum(len(s) for s in data['open_segments'])
    n_land_nodes = sum(len(s) for s in data['land_segments'])
    print(f"  PASSED: All segments are continuous and topologically valid.")
    print(f"  Open boundaries:  {n_open} segments, {n_open_nodes} nodes")
    print(f"  Land boundaries:  {n_land} segments, {n_land_nodes} nodes")
    return True


def check_element_quality(data):
    print("\n--- CHECK: ELEMENT QUALITY ---")
    x, y, elements = data['x'], data['y'], data['elements']

    lat_avg = np.radians(np.mean(y))
    kx = 111320.0 * np.cos(lat_avg)
    ky = 111000.0

    i1, i2, i3 = elements[:, 0] - 1, elements[:, 1] - 1, elements[:, 2] - 1
    P1 = np.column_stack(((x[i1] - np.mean(x)) * kx, (y[i1] - np.mean(y)) * ky))
    P2 = np.column_stack(((x[i2] - np.mean(x)) * kx, (y[i2] - np.mean(y)) * ky))
    P3 = np.column_stack(((x[i3] - np.mean(x)) * kx, (y[i3] - np.mean(y)) * ky))

    L1 = np.linalg.norm(P2 - P1, axis=1)
    L2 = np.linalg.norm(P3 - P2, axis=1)
    L3 = np.linalg.norm(P1 - P3, axis=1)
    min_L = np.minimum(L1, np.minimum(L2, L3))
    max_L = np.maximum(L1, np.maximum(L2, L3))

    def get_angle(v1, v2):
        dot = np.sum(v1 * v2, axis=1)
        norms = np.linalg.norm(v1, axis=1) * np.linalg.norm(v2, axis=1)
        return np.degrees(np.arccos(np.clip(dot / (norms + 1e-12), -1.0, 1.0)))

    A1 = get_angle(P2 - P1, P3 - P1)
    A2 = get_angle(P1 - P2, P3 - P2)
    A3 = get_angle(P1 - P3, P2 - P3)
    min_A = np.minimum(A1, np.minimum(A2, A3))

    # Node topology check
    node_elem_count = np.zeros(data['n_nodes'], dtype=int)
    for row in elements:
        for nid in row:
            node_elem_count[nid - 1] += 1

    isolated = np.sum(node_elem_count == 1)
    degenerate = np.sum(node_elem_count == 2)

    print(f"  Edge lengths:  min={min_L.min():.2f} m, max={max_L.max():.1f} m, "
          f"median={np.median(min_L):.1f} m")
    print(f"  Min angles:    min={min_A.min():.2f} deg, "
          f"median={np.median(min_A):.1f} deg")
    print(f"  Angle < 15 deg:  {np.sum(min_A < 15):,} elements")
    print(f"  Angle < 20 deg:  {np.sum(min_A < 20):,} elements")
    print(f"  Angle < 30 deg:  {np.sum(min_A < 30):,} elements")
    print(f"  Edge < 1 m:      {np.sum(min_L < 1):,} elements")
    print(f"  Node topology:   {isolated} isolated (1 elem), "
          f"{degenerate} degenerate (2 elem)")

    return True


def main():
    base_path = os.path.dirname(os.path.abspath(__file__))
    infile = sys.argv[1] if len(sys.argv) > 1 else os.path.join(base_path, 'hgrid.gr3')

    print("=" * 60)
    print("SCHISM Mesh Validation — Ishigaki Island")
    print("=" * 60)

    data = parse_hgrid(infile)
    if not data:
        return

    print(f"\n  Nodes: {data['n_nodes']:,}")
    print(f"  Elements: {data['n_elems']:,}")

    t_ok = check_topology(data)
    d_ok = check_depths(data)
    b_ok = check_boundaries(data)
    check_element_quality(data)

    print("\n" + "=" * 60)
    if t_ok and d_ok and b_ok:
        print("RESULT: MESH IS VALID FOR SCHISM")
    else:
        print("RESULT: MESH HAS ERRORS")
    print("=" * 60)


if __name__ == "__main__":
    main()
