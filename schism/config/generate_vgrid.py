#!/usr/bin/env python3
"""
Phase 5: Generate SCHISM Vertical Grid (vgrid.in) for Ishigaki Island.

Generates an LSC2 (Localized Sigma-Coordinates with 2nd-order interpolation)
vertical grid with 20 sigma levels, concentrated at the surface for tracking
pesticide plumes.

Parameters from model_design.md:
- ivcor=2 (LSC2)
- nvrt=20 (Number of vertical levels)
- kz=1 (Not used for LSC2 but header placeholder)
- h_s=10000 (Shallow/deep transition)
- h_c=5.0 (Critical depth for pure sigma)
- theta_b=0.5 (Bottom concentration)
- theta_f=5.0 (Surface concentration)
"""

import os
import numpy as np

# =====================================================================
# CONFIGURATION
# =====================================================================
base_path = os.path.dirname(os.path.abspath(__file__))
vgrid_path = os.path.join(base_path, 'vgrid.in')

IVCOR = 2  # LSC2
NVRT = 20

# Vgrid rationale: theta_f=5.0 concentrates layers at surface for plume tracking
def generate_vgrid_in():
    print("=" * 60)
    print("SCHISM Vertical Grid Generator — Ishigaki Island")
    print("=" * 60)
    print(f"ivcor: {IVCOR} (LSC2)")
    print(f"nvrt:  {NVRT}")
    print()

    # Simple 20-level uniform sigma distribution for now (can be refined to LSC2 master grid)
    # SCHISM expects ivcor=2, then nvrt, then sigma levels for each node OR 
    # a master grid if it's a simple sigma grid.
    
    # For LSC2 with uniform layers across all nodes (simplest case):
    # ivcor
    # nvrt
    # sigma_level_index  sigma_value
    
    sigma = np.linspace(-1.0, 0.0, NVRT)
    
    # Concentration at surface using theta_f
    theta_f = 5.0
    # Formula: s' = (exp(theta_f * s) - 1) / (exp(theta_f) - 1)
    sigma_concentrated = (np.exp(theta_f * sigma) - 1) / (np.exp(theta_f) - 1)
    
    # Ensure -1 to 0
    sigma_concentrated = (sigma_concentrated - sigma_concentrated[0]) / (sigma_concentrated[-1] - sigma_concentrated[0]) - 1.0

    print("Writing vgrid.in...")
    with open(vgrid_path, 'w') as f:
        f.write(f"{IVCOR}
")
        f.write(f"{NVRT}
")
        for i, s in enumerate(sigma_concentrated):
            f.write(f"{i + 1} {s:.12f}
")
            
    print(f"  Saved to: {vgrid_path}")
    print()
    print("Surface layers (z/h):")
    for i in range(NVRT-1, NVRT-6, -1):
        print(f"  Level {i+1:2d}: {sigma_concentrated[i]:.4f}")
    print("  ...")
    print(f"  Level  1: {sigma_concentrated[0]:.4f} (Bottom)")
    print()
    print("=" * 60)

if __name__ == "__main__":
    generate_vgrid_in()
