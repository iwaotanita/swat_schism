#!/usr/bin/env python3
"""
Convert SCHISM hgrid.gr3 to GeoPackage for QGIS visualization.

Creates a GeoPackage with two layers:
1. 'elements': Polygons representing the triangular mesh elements, 
               with 'depth_avg' attribute.
2. 'nodes':    Points representing the mesh nodes, with 'depth' attribute.

Usage: python3 export_mesh_to_gis.py
"""

import os
import sys
import numpy as np
import geopandas as gpd
from shapely.geometry import Point, Polygon
from datetime import datetime

# =====================================================================
# CONFIGURATION
# =====================================================================
base_path = os.path.dirname(os.path.abspath(__file__))
hgrid_path = os.path.join(base_path, 'hgrid.gr3')
output_gpkg = os.path.join(base_path, 'ishigaki_mesh_viz.gpkg')

def export_to_gis():
    print("=" * 60)
    print("SCHISM Mesh to QGIS Export — Ishigaki Island")
    print("=" * 60)
    
    if not os.path.exists(hgrid_path):
        print(f"ERROR: {hgrid_path} not found.")
        sys.exit(1)

    # ------------------------------------------------------------------
    # 1. Load hgrid.gr3
    # ------------------------------------------------------------------
    print("Reading hgrid.gr3...")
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
            
        elements_nodes = []
        for i in range(ne):
            line = f.readline().split()
            # Elements are 1-indexed in gr3, converting to 0-indexed
            elements_nodes.append([int(x) - 1 for x in line[2:5]])

    nodes_x = np.array(nodes_x)
    nodes_y = np.array(nodes_y)
    nodes_z = np.array(nodes_z)

    print(f"  Nodes: {np_nodes:,}, Elements: {ne:,}")

    # ------------------------------------------------------------------
    # 2. Create Nodes Layer (Points)
    # ------------------------------------------------------------------
    print("Creating nodes layer...")
    nodes_geometry = [Point(x, y) for x, y in zip(nodes_x, nodes_y)]
    nodes_gdf = gpd.GeoDataFrame({
        'node_id': nodes_id,
        'depth': nodes_z
    }, geometry=nodes_geometry, crs="EPSG:4326")

    # ------------------------------------------------------------------
    # 3. Create Elements Layer (Polygons)
    # ------------------------------------------------------------------
    print("Creating elements layer (this may take a minute for large meshes)...")
    element_geoms = []
    depth_avg = []
    
    for i, el in enumerate(elements_nodes):
        # Extract coordinates for the 3 nodes of the triangle
        poly_coords = [
            (nodes_x[el[0]], nodes_y[el[0]]),
            (nodes_x[el[1]], nodes_y[el[1]]),
            (nodes_x[el[2]], nodes_y[el[2]])
        ]
        element_geoms.append(Polygon(poly_coords))
        # Average depth for the element
        depth_avg.append(np.mean([nodes_z[el[0]], nodes_z[el[1]], nodes_z[el[2]]]))

    elements_gdf = gpd.GeoDataFrame({
        'element_id': range(1, ne + 1),
        'depth_avg': depth_avg
    }, geometry=element_geoms, crs="EPSG:4326")

    # ------------------------------------------------------------------
    # 4. Save to GeoPackage
    # ------------------------------------------------------------------
    print(f"Saving to {output_gpkg}...")
    # Using 'w' for the first layer, 'a' for subsequent layers (if needed) 
    # but GeoDataFrame.to_file handles layers within one file.
    elements_gdf.to_file(output_gpkg, layer='elements', driver="GPKG")
    nodes_gdf.to_file(output_gpkg, layer='nodes', driver="GPKG")

    print()
    print("=" * 60)
    print("EXPORT COMPLETE")
    print("=" * 60)
    print(f"File: {output_gpkg}")
    print("In QGIS:")
    print("  1. Drag and drop the .gpkg file.")
    print("  2. Style the 'elements' layer using 'Graduated' symbology on 'depth_avg'.")
    print("  3. Style the 'nodes' layer to see individual depth points.")

if __name__ == "__main__":
    export_to_gis()
