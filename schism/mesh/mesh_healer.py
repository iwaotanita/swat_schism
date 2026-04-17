#!/usr/bin/env python3
"""
SCHISM Mesh Healer — Ishigaki Island.

Updated to push minimum edge length closer to 5.0m.
"""

import os
import sys
import numpy as np
from scipy.spatial import cKDTree

# =====================================================================
# CONFIGURATION
# =====================================================================
base_path = os.path.dirname(os.path.abspath(__file__))
hgrid_path = os.path.join(base_path, 'hgrid.gr3')
output_path = os.path.join(base_path, 'hgrid.gr3')

# Push towards 5m target
MERGE_THRESHOLD = 4.5  # Meters
ANGLE_THRESHOLD = 10.0 # Degrees

def min_angle(p1, p2, p3):
    v1, v2, v3 = p2-p1, p3-p1, p3-p2
    d1, d2, d3 = np.linalg.norm(v1), np.linalg.norm(v2), np.linalg.norm(v3)
    if d1 < 1e-6 or d2 < 1e-6 or d3 < 1e-6: return 0.0
    a1 = np.degrees(np.arccos(np.clip(np.dot(v1, v2)/(d1*d2), -1, 1)))
    a2 = np.degrees(np.arccos(np.clip(np.dot(-v1, v3)/(d1*d3), -1, 1)))
    return min(a1, a2, 180 - a1 - a2)

def heal():
    print("=" * 60)
    print(f"Mesh Healer (Target: {MERGE_THRESHOLD}m) — Ishigaki Island")
    print("=" * 60)

    if not os.path.exists(hgrid_path):
        print(f"ERROR: {hgrid_path} not found.")
        return

    # 1. LOAD DATA
    print("Reading hgrid.gr3...")
    with open(hgrid_path, 'r', encoding='utf-8') as f:
        header = f.readline().strip()
        line2 = f.readline().split()
        ne_in, nn_in = int(line2[0]), int(line2[1])
        nodes = []
        for _ in range(nn_in):
            nodes.append(f.readline().split())
        nodes = np.array(nodes, dtype=float)
        
        elements = []
        for _ in range(ne_in):
            elements.append(f.readline().split())
        elements = np.array(elements, dtype=int)[:, 2:5] - 1
        boundaries = f.readlines()

    # 2. FIND NODES TO MERGE
    print(f"Collapsing edges smaller than {MERGE_THRESHOLD}m...")
    lat_avg = np.radians(np.mean(nodes[:, 2]))
    kx, ky = 111320.0 * np.cos(lat_avg), 111000.0
    coords_m = np.column_stack(((nodes[:, 1]-np.mean(nodes[:, 1]))*kx, (nodes[:, 2]-np.mean(nodes[:, 2]))*ky))
    
    tree = cKDTree(coords_m)
    pairs = list(tree.query_pairs(MERGE_THRESHOLD))
    
    parent = np.arange(nn_in)
    def find(i):
        root = i
        while parent[root] != root: root = parent[root]
        while parent[i] != root:
            nxt = parent[i]
            parent[i] = root
            i = nxt
        return root

    for i, j in pairs:
        root_i, root_j = find(i), find(j)
        if root_i != root_j: parent[max(root_i, root_j)] = min(root_i, root_j)

    full_map = np.array([find(i) for i in range(nn_in)])

    # 3. FILTER ELEMENTS
    print(f"Filtering triangles (Angle floor: {ANGLE_THRESHOLD}°)...")
    valid_elements = []
    for el in elements:
        new_el = [full_map[el[0]], full_map[el[1]], full_map[el[2]]]
        if len(set(new_el)) < 3: continue
        if min_angle(coords_m[new_el[0]], coords_m[new_el[1]], coords_m[new_el[2]]) < ANGLE_THRESHOLD: continue
        valid_elements.append(new_el)
    
    valid_elements = np.array(valid_elements)

    # 4. RE-INDEX
    print("Removing isolated nodes...")
    used_nodes_mask = np.zeros(nn_in, dtype=bool)
    used_nodes_mask[valid_elements] = True
    used_indices = np.where(used_nodes_mask)[0]
    
    reindex = np.zeros(nn_in, dtype=int) - 1
    reindex[used_indices] = np.arange(len(used_indices))
    
    final_nodes = nodes[used_indices]
    final_elements = reindex[valid_elements] + 1

    # 5. FIX BOUNDARY STRINGS
    print("Updating boundary segments...")
    new_boundaries = []
    line_idx = 0
    while line_idx < len(boundaries):
        line = boundaries[line_idx]
        if "boundary" in line and "=" in line and "Total" not in line:
            new_boundaries.append("PLACEHOLDER") 
            header_text = line.split("=")[1].strip()
            n_orig = int(line.split()[0])
            line_idx += 1
            b_list = []
            for _ in range(n_orig):
                old_id = int(boundaries[line_idx].strip())
                new_id = reindex[full_map[old_id - 1]] + 1
                if new_id > 0 and (not b_list or b_list[-1] != new_id):
                    b_list.append(new_id)
                line_idx += 1
            new_boundaries[-1] = f"{len(b_list)} 0 = {header_text}\n"
            for node_id in b_list: new_boundaries.append(f"{node_id}\n")
        else:
            new_boundaries.append(line)
            line_idx += 1

    # 6. WRITE FILE
    print(f"Writing updated hgrid.gr3...")
    with open(output_path, 'w') as f:
        f.write(f"{header} (Healed: target 5m)\n")
        f.write(f"{len(final_elements)} {len(final_nodes)}\n")
        for i, row in enumerate(final_nodes):
            f.write(f"{i+1} {row[1]:.12e} {row[2]:.12e} {row[3]:.12e}\n")
        for i, el in enumerate(final_elements):
            f.write(f"{i+1} 3 {el[0]} {el[1]} {el[2]}\n")
        f.writelines(new_boundaries)

    print(f"DONE. Removed {nn_in - len(final_nodes):,} nodes.")
    print("=" * 60)

if __name__ == "__main__":
    heal()
