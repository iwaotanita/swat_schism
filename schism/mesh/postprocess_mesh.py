#!/usr/bin/env python3
"""
Post-process SCHISM hgrid.gr3: remove degenerate elements, fix hanging nodes,
and heal boundary gaps.

Adapted from Solomon Islands postprocess scripts:
  fix_orientation.py, remove_hanging_nodes.py, heal_gaps.py
"""

import sys
import os
import numpy as np
from collections import defaultdict


def load_hgrid(filepath):
    """Load hgrid.gr3 into structured data."""
    print(f"Loading {filepath}...")
    with open(filepath, 'r') as f:
        header = f.readline().strip()
        ne, nn = map(int, f.readline().split())

        node_x = np.zeros(nn)
        node_y = np.zeros(nn)
        node_h = np.zeros(nn)
        for i in range(nn):
            parts = f.readline().split()
            node_x[i] = float(parts[1])
            node_y[i] = float(parts[2])
            node_h[i] = float(parts[3])

        elements = np.zeros((ne, 3), dtype=int)  # 1-indexed
        for i in range(ne):
            parts = f.readline().split()
            elements[i] = [int(parts[2]), int(parts[3]), int(parts[4])]

        open_segs = []
        land_segs = []

        line = f.readline()
        if line and "=" in line:
            n_open = int(line.split("=")[0].strip())
            f.readline()
            for _ in range(n_open):
                line = f.readline()
                count = int(line.split()[0])
                seg = [int(f.readline().strip()) for _ in range(count)]
                open_segs.append(seg)

            line = f.readline()
            if line and "=" in line:
                n_land = int(line.split("=")[0].strip())
                f.readline()
                for _ in range(n_land):
                    line = f.readline()
                    count = int(line.split()[0])
                    seg = [int(f.readline().strip()) for _ in range(count)]
                    land_segs.append(seg)

    print(f"  Nodes: {nn:,}, Elements: {ne:,}")
    print(f"  Open boundaries: {len(open_segs)}, Land boundaries: {len(land_segs)}")
    return header, node_x, node_y, node_h, elements, open_segs, land_segs


def save_hgrid(filepath, header, node_x, node_y, node_h, elements,
               open_segs, land_segs):
    """Write hgrid.gr3."""
    nn = len(node_x)
    ne = len(elements)
    print(f"Writing {filepath}...")
    print(f"  Nodes: {nn:,}, Elements: {ne:,}")
    with open(filepath, 'w') as f:
        f.write(f"{header}\n")
        f.write(f"{ne} {nn}\n")
        for i in range(nn):
            f.write(f"{i + 1} {node_x[i]:.12e} {node_y[i]:.12e} "
                    f"{node_h[i]:.12e}\n")
        for i in range(ne):
            f.write(f"{i + 1} 3 {elements[i, 0]} {elements[i, 1]} "
                    f"{elements[i, 2]}\n")

        f.write(f"{len(open_segs)} = Number of open boundaries\n")
        f.write(f"{sum(len(s) for s in open_segs)} = Total open boundary nodes\n")
        for i, s in enumerate(open_segs):
            f.write(f"{len(s)} 0 = Open boundary {i + 1}\n")
            for n in s:
                f.write(f"{n}\n")

        f.write(f"{len(land_segs)} = Number of land boundaries\n")
        f.write(f"{sum(len(s) for s in land_segs)} = Total land boundary nodes\n")
        for i, s in enumerate(land_segs):
            f.write(f"{len(s)} 0 = Land boundary {i + 1}\n")
            for n in s:
                f.write(f"{n}\n")
    print(f"  Saved: {filepath}")


def compute_signed_area(node_x, node_y, elements):
    """Compute signed area of each triangle (positive = CCW)."""
    i1 = elements[:, 0] - 1
    i2 = elements[:, 1] - 1
    i3 = elements[:, 2] - 1
    return 0.5 * ((node_x[i2] - node_x[i1]) * (node_y[i3] - node_y[i1]) -
                  (node_x[i3] - node_x[i1]) * (node_y[i2] - node_y[i1]))


def step1_remove_degenerates(node_x, node_y, node_h, elements,
                             open_segs, land_segs):
    """Remove elements with near-zero area."""
    print("\n--- STEP 1: Remove degenerate elements ---")
    area = compute_signed_area(node_x, node_y, elements)
    abs_area = np.abs(area)

    # Threshold: area < 1e-14 deg^2 is degenerate (~0.01 m^2)
    degenerate = abs_area < 1e-14
    n_degen = np.sum(degenerate)

    if n_degen == 0:
        print("  No degenerate elements found.")
        return elements, open_segs, land_segs

    print(f"  Removing {n_degen} degenerate elements")
    elements = elements[~degenerate]

    # Re-number elements (1-indexed node IDs stay the same)
    return elements, open_segs, land_segs


def step2_fix_orientation(node_x, node_y, elements):
    """Ensure all elements are CCW."""
    print("\n--- STEP 2: Fix element orientation ---")
    area = compute_signed_area(node_x, node_y, elements)
    cw_mask = area < 0

    n_cw = np.sum(cw_mask)
    if n_cw == 0:
        print("  All elements already CCW.")
        return elements

    print(f"  Flipping {n_cw} CW elements to CCW")
    # Swap n2 and n3 for CW elements
    elements[cw_mask, 1], elements[cw_mask, 2] = (
        elements[cw_mask, 2].copy(), elements[cw_mask, 1].copy())

    # Verify
    area2 = compute_signed_area(node_x, node_y, elements)
    remaining = np.sum(area2 <= 0)
    if remaining > 0:
        print(f"  WARNING: {remaining} elements still non-CCW after fix")
    else:
        print("  All elements now CCW.")
    return elements


def step3_remove_hanging_nodes(node_x, node_y, node_h, elements,
                               open_segs, land_segs):
    """Remove nodes not referenced by any element, re-index."""
    print("\n--- STEP 3: Remove hanging nodes ---")
    nn = len(node_x)
    referenced = set()
    for row in elements:
        referenced.update(row)

    all_nodes = set(range(1, nn + 1))
    hanging = sorted(all_nodes - referenced)
    hanging_set = set(hanging)

    if not hanging:
        print("  No hanging nodes found.")
        return node_x, node_y, node_h, elements, open_segs, land_segs

    print(f"  Hanging nodes: {len(hanging)}")

    # Build re-index map
    new_id = {}
    counter = 1
    for old in range(1, nn + 1):
        if old not in hanging_set:
            new_id[old] = counter
            counter += 1
    nn_new = counter - 1

    # Filter nodes
    keep_mask = np.array([i + 1 not in hanging_set for i in range(nn)])
    node_x = node_x[keep_mask]
    node_y = node_y[keep_mask]
    node_h = node_h[keep_mask]

    # Re-index elements
    for i in range(len(elements)):
        for j in range(3):
            elements[i, j] = new_id[elements[i, j]]

    # Re-index boundaries, drop degenerate segments
    def reindex_segs(segs, label):
        new_segs = []
        for idx, seg in enumerate(segs):
            filtered = [new_id[n] for n in seg if n not in hanging_set]
            if len(filtered) >= 2:
                new_segs.append(filtered)
            else:
                print(f"  Dropped {label} boundary {idx + 1} (degenerate)")
        return new_segs

    open_segs = reindex_segs(open_segs, "Open")
    land_segs = reindex_segs(land_segs, "Land")

    print(f"  Nodes: {nn} -> {nn_new}")
    return node_x, node_y, node_h, elements, open_segs, land_segs


def step0_collapse_short_edges(node_x, node_y, node_h, elements,
                               open_segs, land_segs, min_edge_m):
    """Merge node pairs whose edge length < min_edge_m (hard floor enforcement).

    Uses equirectangular metres. Builds a KD-tree of node positions and for
    every pair within min_edge_m, maps the higher-ID node to the lower-ID
    representative (union-find). All element + boundary references are
    rewritten; resulting zero-area elements are left for step1 to drop.
    """
    print(f"\n--- STEP 0: Collapse edges shorter than {min_edge_m}m ---")
    nn = len(node_x)
    lat0 = float(np.mean(node_y))
    kx = 111320.0 * np.cos(np.radians(lat0))
    ky = 111000.0
    coords_m = np.column_stack((node_x * kx, node_y * ky))

    from scipy.spatial import cKDTree
    tree = cKDTree(coords_m)
    pairs = tree.query_pairs(r=min_edge_m)
    if not pairs:
        print("  No sub-floor node pairs found.")
        return node_x, node_y, node_h, elements, open_segs, land_segs

    # Union-find: always point higher-ID → lower-ID representative
    parent = np.arange(nn)

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for a, b in pairs:
        ra, rb = find(a), find(b)
        if ra == rb:
            continue
        lo, hi = (ra, rb) if ra < rb else (rb, ra)
        parent[hi] = lo

    remap = np.array([find(i) for i in range(nn)])
    n_merged = int((remap != np.arange(nn)).sum())
    print(f"  Collapsed {n_merged} nodes ({len(pairs)} close pairs)")

    # Rewrite elements (1-indexed → 0-indexed remap → 1-indexed)
    for i in range(len(elements)):
        for j in range(3):
            elements[i, j] = remap[elements[i, j] - 1] + 1

    # Rewrite boundary node lists, compressing consecutive duplicates
    def rewrite(segs):
        out = []
        for seg in segs:
            new = [remap[n - 1] + 1 for n in seg]
            dedup = [new[0]]
            for n in new[1:]:
                if n != dedup[-1]:
                    dedup.append(n)
            if len(dedup) >= 2:
                out.append(dedup)
        return out

    return node_x, node_y, node_h, elements, rewrite(open_segs), rewrite(land_segs)


def step4_heal_boundary_gaps(node_x, node_y, elements, open_segs, land_segs):
    """Fix boundary gaps by finding connecting paths through mesh edges."""
    print("\n--- STEP 4: Heal boundary gaps ---")

    # Build edge set from elements
    edge_set = set()
    edge_adj = defaultdict(set)
    for row in elements:
        for a, b in [(row[0], row[1]), (row[1], row[2]), (row[2], row[0])]:
            edge_set.add((min(a, b), max(a, b)))
            edge_adj[a].add(b)
            edge_adj[b].add(a)

    def check_and_heal_seg(seg, label):
        """Check segment continuity; if gap found, try to fill via BFS."""
        healed = [seg[0]]
        gaps_fixed = 0
        for k in range(len(seg) - 1):
            n1, n2 = seg[k], seg[k + 1]
            edge = (min(n1, n2), max(n1, n2))
            if edge in edge_set:
                healed.append(n2)
            else:
                # BFS to find shortest path from n1 to n2
                path = bfs_path(edge_adj, n1, n2, max_steps=20)
                if path and len(path) > 2:
                    healed.extend(path[1:])  # skip n1, include n2
                    gaps_fixed += 1
                else:
                    # Can't heal — just keep the gap
                    healed.append(n2)
        if gaps_fixed > 0:
            print(f"  {label}: healed {gaps_fixed} gap(s)")
        return healed

    def bfs_path(adj, start, end, max_steps=20):
        """BFS shortest path between two nodes in mesh adjacency."""
        if start == end:
            return [start]
        visited = {start}
        queue = [(start, [start])]
        while queue:
            current, path = queue.pop(0)
            if len(path) > max_steps:
                continue
            for neighbor in adj[current]:
                if neighbor == end:
                    return path + [end]
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append((neighbor, path + [neighbor]))
        return None

    total_gaps = 0
    for btype, segs in [("Open", open_segs), ("Land", land_segs)]:
        for i in range(len(segs)):
            seg = segs[i]
            # Check for gaps
            has_gap = False
            for k in range(len(seg) - 1):
                edge = (min(seg[k], seg[k + 1]), max(seg[k], seg[k + 1]))
                if edge not in edge_set:
                    has_gap = True
                    break
            if has_gap:
                segs[i] = check_and_heal_seg(seg, f"{btype} bnd {i + 1}")
                total_gaps += 1

    if total_gaps == 0:
        print("  No boundary gaps found.")
    else:
        print(f"  Processed {total_gaps} boundary segment(s) with gaps.")

    return open_segs, land_segs


def main():
    print("=" * 60)
    print("SCHISM Mesh Post-Processing — Ishigaki Island")
    print("=" * 60)

    base_path = os.path.dirname(os.path.abspath(__file__))
    infile = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        base_path, 'hgrid.gr3')
    outfile = sys.argv[2] if len(sys.argv) > 2 else infile

    header, node_x, node_y, node_h, elements, open_segs, land_segs = \
        load_hgrid(infile)

    # Step 0: Collapse sub-floor edges (hard 5m floor)
    node_x, node_y, node_h, elements, open_segs, land_segs = \
        step0_collapse_short_edges(
            node_x, node_y, node_h, elements, open_segs, land_segs,
            min_edge_m=5.0)

    # Step 1: Remove degenerate elements
    elements, open_segs, land_segs = step1_remove_degenerates(
        node_x, node_y, node_h, elements, open_segs, land_segs)

    # Step 2: Fix orientation (CCW)
    elements = step2_fix_orientation(node_x, node_y, elements)

    # Step 3: Remove hanging nodes
    node_x, node_y, node_h, elements, open_segs, land_segs = \
        step3_remove_hanging_nodes(
            node_x, node_y, node_h, elements, open_segs, land_segs)

    # Step 4: Heal boundary gaps
    open_segs, land_segs = step4_heal_boundary_gaps(
        node_x, node_y, elements, open_segs, land_segs)

    # Save
    save_hgrid(outfile, header, node_x, node_y, node_h, elements,
               open_segs, land_segs)

    print("\n" + "=" * 60)
    print("POST-PROCESSING COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    main()
