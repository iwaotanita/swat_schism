#!/usr/bin/env python3
"""
Export SCHISM mesh to GeoJSON for QGIS visualization.

Adapted from Solomon Islands export_mesh_to_geojson.py.
Creates color-coded layers showing:
- Node topology quality (isolated, degenerate, marginal, good)
- Element quality distribution
"""

import json
import os
import sys
import numpy as np
from collections import defaultdict


def parse_hgrid(filepath):
    """Read SCHISM hgrid.gr3 and return nodes dict and elements list."""
    print(f"Reading mesh: {filepath}")
    nodes = {}
    elements = []

    with open(filepath, 'r') as f:
        lines = f.readlines()

    header = lines[1].split()
    ne = int(header[0])
    np_nodes = int(header[1])

    for i in range(2, 2 + np_nodes):
        parts = lines[i].split()
        node_id = int(parts[0])
        x = float(parts[1])
        y = float(parts[2])
        h = float(parts[3])
        nodes[node_id] = (x, y, h)

    for i in range(2 + np_nodes, 2 + np_nodes + ne):
        parts = lines[i].split()
        n1 = int(parts[2])
        n2 = int(parts[3])
        n3 = int(parts[4])
        elements.append((n1, n2, n3))

    print(f"  Nodes: {len(nodes):,}")
    print(f"  Elements: {len(elements):,}")
    return nodes, elements


def triangle_quality(nodes, n1, n2, n3):
    """Compute shape quality ratio (1.0 = equilateral, higher = worse)."""
    p1 = np.array([nodes[n1][0], nodes[n1][1]])
    p2 = np.array([nodes[n2][0], nodes[n2][1]])
    p3 = np.array([nodes[n3][0], nodes[n3][1]])

    a = np.linalg.norm(p2 - p3)
    b = np.linalg.norm(p3 - p1)
    c = np.linalg.norm(p1 - p2)

    s = (a + b + c) / 2
    if s <= 0 or s < max(a, b, c):
        return 1e10
    area = np.sqrt(max(0, s * (s - a) * (s - b) * (s - c)))
    if area < 1e-12:
        return 1e10
    return (a + b + c) ** 2 / (12 * np.sqrt(3) * area)


def create_nodes_geojson(nodes, elements, output_file):
    """Create GeoJSON with color-coded nodes by topology class."""
    print(f"\nCreating node GeoJSON: {output_file}")

    node_elements = defaultdict(list)
    for elem_idx, (n1, n2, n3) in enumerate(elements):
        node_elements[n1].append(elem_idx)
        node_elements[n2].append(elem_idx)
        node_elements[n3].append(elem_idx)

    features = []
    stats = {'isolated': 0, 'degenerate': 0, 'marginal': 0, 'good': 0}

    for node_id, (x, y, h) in nodes.items():
        nc = len(node_elements[node_id])
        if nc == 1:
            tclass, color = "isolated", "#FF0000"
        elif nc == 2:
            tclass, color = "degenerate", "#FF6600"
        elif nc == 3:
            tclass, color = "marginal", "#FFFF00"
        else:
            tclass, color = "good", "#00FF00"

        features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [x, y]},
            "properties": {
                "node_id": node_id,
                "depth_m": round(h, 3),
                "topology_class": tclass,
                "neighbor_count": nc,
                "color": color,
            }
        })
        stats[tclass] += 1

    geojson = {
        "type": "FeatureCollection",
        "features": features,
    }

    with open(output_file, 'w') as f:
        json.dump(geojson, f)

    print(f"  Saved {output_file}")
    print(f"  Node statistics:")
    print(f"    Isolated (1 neighbor):  {stats['isolated']}")
    print(f"    Degenerate (2):         {stats['degenerate']}")
    print(f"    Marginal (3):           {stats['marginal']}")
    print(f"    Good (4+):              {stats['good']}")
    return stats


def create_elements_geojson(nodes, elements, output_file):
    """Create GeoJSON with color-coded elements by quality."""
    print(f"\nCreating element GeoJSON: {output_file}")

    features = []
    qualities = []

    for elem_idx, (n1, n2, n3) in enumerate(elements):
        q = triangle_quality(nodes, n1, n2, n3)
        qualities.append(q)

        if q < 1.2:
            qclass, color = "good", "#00FF00"
        elif q < 1.5:
            qclass, color = "acceptable", "#FFFF00"
        else:
            qclass, color = "poor", "#FF0000"

        x1, y1, _ = nodes[n1]
        x2, y2, _ = nodes[n2]
        x3, y3, _ = nodes[n3]

        features.append({
            "type": "Feature",
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[x1, y1], [x2, y2], [x3, y3], [x1, y1]]]
            },
            "properties": {
                "element_id": elem_idx + 1,
                "quality": round(q, 2),
                "quality_class": qclass,
                "color": color,
            }
        })

    geojson = {
        "type": "FeatureCollection",
        "features": features,
    }

    with open(output_file, 'w') as f:
        json.dump(geojson, f)

    good = sum(1 for q in qualities if q < 1.2)
    acceptable = sum(1 for q in qualities if 1.2 <= q < 1.5)
    poor = sum(1 for q in qualities if q >= 1.5)

    print(f"  Saved {output_file}")
    print(f"  Element statistics:")
    print(f"    Good (q < 1.2):        {good}")
    print(f"    Acceptable (1.2-1.5):  {acceptable}")
    print(f"    Poor (q > 1.5):        {poor}")
    print(f"    Mean quality:          {np.mean(qualities):.2f}")
    print(f"    Max quality:           {np.max(qualities):.2f}")


def main():
    print("=" * 60)
    print("Export Mesh to GeoJSON — Ishigaki Island")
    print("=" * 60)

    base_path = os.path.dirname(os.path.abspath(__file__))
    mesh_file = sys.argv[1] if len(sys.argv) > 1 else os.path.join(base_path, 'hgrid.gr3')

    if not os.path.exists(mesh_file):
        print(f"ERROR: {mesh_file} not found.")
        return 1

    nodes, elements = parse_hgrid(mesh_file)

    nodes_out = os.path.join(base_path, 'mesh_nodes.geojson')
    elements_out = os.path.join(base_path, 'mesh_elements.geojson')

    create_nodes_geojson(nodes, elements, nodes_out)
    create_elements_geojson(nodes, elements, elements_out)

    print("\n" + "=" * 60)
    print("GeoJSON export complete.")
    print("=" * 60)
    print(f"\nTo visualize in QGIS:")
    print(f"  1. Layer -> Add Layer -> Add Vector Layer")
    print(f"  2. Select {os.path.basename(nodes_out)} or {os.path.basename(elements_out)}")
    print(f"  3. Right-click layer -> Properties -> Symbology")
    print(f"  4. Choose 'Categorized', set Column = 'topology_class' or 'quality_class'")
    print(f"  5. Click 'Classify'")
    return 0


if __name__ == '__main__':
    sys.exit(main())
