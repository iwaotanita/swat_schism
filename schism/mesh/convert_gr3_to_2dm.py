#!/usr/bin/env python3
"""
Convert SCHISM hgrid.gr3 to SMS 2DM format for QGIS visualization.

The .2dm format is a standard mesh format natively supported by QGIS 
(via the MDAL provider) and other GIS/modeling software.

Usage: python3 convert_gr3_to_2dm.py
"""

import os
import sys

# =====================================================================
# CONFIGURATION
# =====================================================================
base_path = os.path.dirname(os.path.abspath(__file__))
hgrid_path = os.path.join(base_path, 'hgrid.gr3')
output_2dm = os.path.join(base_path, 'hgrid.2dm')

def convert():
    print("=" * 60)
    print("SCHISM to 2DM Converter — Ishigaki Island")
    print("=" * 60)
    
    if not os.path.exists(hgrid_path):
        print(f"ERROR: {hgrid_path} not found.")
        sys.exit(1)

    print(f"Reading {hgrid_path}...")
    with open(hgrid_path, 'r', encoding='utf-8') as f_in:
        # Header
        header = f_in.readline().strip()
        # Num Elements, Num Nodes
        try:
            line2 = f_in.readline().split()
            ne, np_nodes = int(line2[0]), int(line2[1])
        except (ValueError, IndexError):
            print("ERROR: Invalid hgrid.gr3 header format.")
            sys.exit(1)

        print(f"  Nodes: {np_nodes:,}, Elements: {ne:,}")
        
        # 1. Read Nodes
        print("Reading nodes...")
        node_lines = []
        for i in range(np_nodes):
            line = f_in.readline().split()
            if not line: break
            node_id = line[0]
            x, y, z = line[1], line[2], line[3]
            node_lines.append(f"ND {node_id} {x} {y} {z}\n")
            
        # 2. Read Elements
        print("Reading elements...")
        element_lines = []
        for i in range(ne):
            line = f_in.readline().split()
            if not line: break
            el_id = line[0]
            # line[1] is '3' (number of nodes in triangle)
            n1, n2, n3 = line[2], line[3], line[4]
            element_lines.append(f"E3T {el_id} {n1} {n2} {n3} 1\n")

    # 3. Write .2dm
    print(f"Writing {output_2dm}...")
    with open(output_2dm, 'w', encoding='utf-8') as f_out:
        f_out.write("MESH2D\n")
        f_out.writelines(element_lines)
        f_out.writelines(node_lines)

    print()
    print("=" * 60)
    print("CONVERSION COMPLETE")
    print("=" * 60)
    print(f"File: {output_2dm}")
    print("In QGIS:")
    print("  1. Drag and drop hgrid.2dm.")
    print("  2. Style via Layer Properties -> Symbology.")

if __name__ == "__main__":
    convert()
