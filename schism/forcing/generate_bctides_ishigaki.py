#!/usr/bin/env python3
"""
Generate bctides.in with TPXO10 tidal harmonics for Ishigaki SCHISM.

Adapted from Solomon Islands generate_bctides_tidal.py.

Combines:
- Tidal potential (ntip=8) for astronomical body force
- Boundary tidal frequencies (nbfr=8) with amplitudes/phases from TPXO10
- iettype=5: tidal harmonics + subtidal from elev2D.th.nc
- ifltype=-4: velocity nudging from uv3D.th.nc
- itetype=4, isatype=4: T/S nudging from 3D.th.nc

Usage:
    python generate_bctides_ishigaki.py
"""

import os
import sys
import numpy as np
import netCDF4 as nc
from scipy.interpolate import RegularGridInterpolator
from datetime import datetime

# =====================================================================
# CONFIGURATION
# =====================================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
HGRID_FILE = os.path.join(BASE_DIR, '..', 'mesh', 'hgrid.gr3')
OUTPUT_FILE = os.path.join(BASE_DIR, 'bctides.in')

# TPXO10 atlas data — reuse from Solomon project
TPXO_DIR = os.path.expanduser(
    '~/documents/echinoderm_data/solomon_namako_project/modeling/'
    'tide_level/TPXO10_atlas_v2_nc')

# Simulation start date (adjust to match param.nml)
START_DATE = datetime(2024, 1, 1, 0, 0, 0)  # UTC

# 8 major tidal constituents
CONSTITUENTS = ['m2', 's2', 'n2', 'k2', 'k1', 'o1', 'p1', 'q1']

# Tidal angular speeds in degrees per hour (Cartwright & Tayler 1971)
TIDAL_SPEED_DEG_HR = {
    'm2': 28.9841042, 's2': 30.0000000, 'n2': 28.4397295, 'k2': 30.0821373,
    'k1': 15.0410686, 'o1': 13.9430356, 'p1': 14.9589314, 'q1': 13.3986609,
}

# Species type: 1=diurnal, 2=semi-diurnal
SPECIES = {
    'm2': 2, 's2': 2, 'n2': 2, 'k2': 2,
    'k1': 1, 'o1': 1, 'p1': 1, 'q1': 1,
}

# Tidal potential amplitudes (m) — Cartwright & Edden (1973)
TIDAL_POTENTIAL_AMP = {
    'm2': 0.242334, 's2': 0.112743, 'n2': 0.046398, 'k2': 0.030704,
    'k1': 0.141565, 'o1': 0.100514, 'p1': 0.046843, 'q1': 0.019256,
}

# Boundary nudging strengths
VOBC1, VOBC2 = 1.0, 1.0  # velocity nudging: inflow, outflow
TROBC_T = 1.0  # temperature nudging
TROBC_S = 1.0  # salinity nudging


# =====================================================================
# TIDAL ASTRONOMY
# =====================================================================

def compute_astronomical_params(date):
    """Compute tidal nodal factors (f) and equilibrium arguments (V0+u)."""
    d = (date - datetime(2000, 1, 1, 12, 0, 0)).total_seconds() / 86400.0
    T = d / 36525.0

    s = (218.3165 + 481267.8813 * T) % 360
    h = (280.4661 + 36000.7698 * T) % 360
    p = (83.3535 + 4069.0137 * T) % 360
    N = (125.0445 - 1934.1363 * T) % 360
    N_rad = np.radians(N)

    GMST = (280.4606184 + 360.98564736629 * d) % 360
    tau = GMST - h

    results = {}

    # Semi-diurnal
    results['m2'] = {
        'f': 1.0 - 0.037 * np.cos(N_rad),
        'V0u': (2 * tau + 2 * (h - s) + (-2.14 * np.sin(N_rad))) % 360}
    results['s2'] = {'f': 1.0, 'V0u': (2 * tau) % 360}
    results['n2'] = {
        'f': 1.0 - 0.037 * np.cos(N_rad),
        'V0u': (2 * tau + 2 * h - 3 * s + p + (-2.14 * np.sin(N_rad))) % 360}
    results['k2'] = {
        'f': 1.024 + 0.286 * np.cos(N_rad),
        'V0u': (2 * tau + 2 * h + (-17.74 * np.sin(N_rad))) % 360}

    # Diurnal
    results['k1'] = {
        'f': 1.006 + 0.115 * np.cos(N_rad),
        'V0u': (tau + h + 90 + (-8.86 * np.sin(N_rad))) % 360}
    results['o1'] = {
        'f': 1.009 + 0.187 * np.cos(N_rad),
        'V0u': (tau - 2 * s + h - 90 + (10.80 * np.sin(N_rad))) % 360}
    results['p1'] = {'f': 1.0, 'V0u': (tau - h - 90) % 360}
    results['q1'] = {
        'f': 1.009 + 0.187 * np.cos(N_rad),
        'V0u': (tau - 3 * s + h + p - 90 + (10.80 * np.sin(N_rad))) % 360}

    return results


# =====================================================================
# MESH / BOUNDARY READING
# =====================================================================

def read_open_boundaries(filepath):
    """Read open boundary segments and node coordinates from hgrid.gr3."""
    print(f"Reading open boundaries from {filepath}...")
    with open(filepath, 'r') as f:
        f.readline()  # header
        ne, nn = [int(x) for x in f.readline().split()[:2]]

        coords = {}
        for _ in range(nn):
            parts = f.readline().split()
            coords[int(parts[0])] = (float(parts[1]), float(parts[2]))

        for _ in range(ne):
            f.readline()

        line = f.readline()
        if not line.strip():
            return [], coords
        n_open = int(line.split()[0])
        f.readline()  # total boundary nodes

        segments = []
        for _ in range(n_open):
            n_nodes = int(f.readline().split()[0])
            seg = [int(f.readline().strip()) for _ in range(n_nodes)]
            segments.append(seg)

    total = sum(len(s) for s in segments)
    print(f"  {n_open} open boundary segments, {total} total boundary nodes")
    return segments, coords


# =====================================================================
# TPXO10 INTERPOLATION
# =====================================================================

def interpolate_tpxo10(constituent, bnd_lons, bnd_lats):
    """Interpolate TPXO10 elevation harmonics at boundary nodes."""
    h_file = os.path.join(TPXO_DIR, f'h_{constituent}_tpxo10_atlas_30_v2.nc')
    if not os.path.exists(h_file):
        print(f"  WARNING: {h_file} not found")
        return None

    with nc.Dataset(h_file, 'r') as ds:
        lon = ds.variables['lon_z'][:]
        lat = ds.variables['lat_z'][:]

        # TPXO uses 0-360 longitude
        mesh_lons = bnd_lons.copy()
        if np.any(mesh_lons < 0):
            mesh_lons[mesh_lons < 0] += 360.0

        l_idx = np.where(
            (lon >= mesh_lons.min() - 1) & (lon <= mesh_lons.max() + 1))[0]
        t_idx = np.where(
            (lat >= bnd_lats.min() - 1) & (lat <= bnd_lats.max() + 1))[0]

        sub_lon = lon[l_idx]
        sub_lat = lat[t_idx]
        hRe = ds.variables['hRe'][l_idx][:, t_idx]
        hIm = ds.variables['hIm'][l_idx][:, t_idx]

    interp_re = RegularGridInterpolator(
        (sub_lon, sub_lat), hRe, method='linear',
        fill_value=0, bounds_error=False)
    interp_im = RegularGridInterpolator(
        (sub_lon, sub_lat), hIm, method='linear',
        fill_value=0, bounds_error=False)

    pts = np.column_stack((mesh_lons, bnd_lats))
    vals_re = interp_re(pts)
    vals_im = interp_im(pts)

    # TPXO stores in millimeters
    amp = np.sqrt(vals_re**2 + vals_im**2) / 1000.0
    phase = np.degrees(np.arctan2(-vals_im, vals_re))
    phase = np.mod(phase, 360.0)

    return amp, phase


# =====================================================================
# WRITE BCTIDES.IN
# =====================================================================

def write_bctides(segments, node_coords, astro, tpxo_results):
    """Write SCHISM bctides.in with tidal harmonics."""
    n_const = len(CONSTITUENTS)
    print(f"\nWriting {OUTPUT_FILE}...")

    with open(OUTPUT_FILE, 'w') as f:
        f.write(f"{START_DATE.strftime('%d/%m/%Y %H:%M:%S')} UTC\n")

        # Tidal potential
        f.write(f"{n_const} 0. !ntip tip_dp\n")
        for c in CONSTITUENTS:
            freq_rad_s = TIDAL_SPEED_DEG_HR[c] * np.pi / 180.0 / 3600.0
            f.write(f"{c.upper()}\n")
            f.write(f"  {SPECIES[c]} {TIDAL_POTENTIAL_AMP[c]:.6f} "
                    f"{freq_rad_s:.10e} {astro[c]['f']:.6f} "
                    f"{astro[c]['V0u']:.4f}\n")

        # Boundary frequencies
        f.write(f"{n_const} !nbfr\n")
        for c in CONSTITUENTS:
            freq_rad_s = TIDAL_SPEED_DEG_HR[c] * np.pi / 180.0 / 3600.0
            f.write(f"{c.upper()}\n")
            f.write(f"  {freq_rad_s:.10e} {astro[c]['f']:.6f} "
                    f"{astro[c]['V0u']:.4f}\n")

        # Open boundaries
        f.write(f"{len(segments)} !nope\n")

        node_ptr = 0
        for i, seg in enumerate(segments):
            n_nodes = len(seg)
            f.write(f"{n_nodes} 5 -4 4 4 ! Boundary {i + 1}\n")

            # Elevation harmonics
            for c in CONSTITUENTS:
                f.write(f"{c.upper()}\n")
                amp, phase = tpxo_results[c]
                for j in range(n_nodes):
                    idx = node_ptr + j
                    f.write(f"  {amp[idx]:.6f} {phase[idx]:.4f}\n")

            # Velocity nudging
            f.write(f"  {VOBC1} {VOBC2} !vobc1 vobc2\n")
            # Temperature nudging
            f.write(f"  {TROBC_T} !trobc for T\n")
            # Salinity nudging
            f.write(f"  {TROBC_S} !trobc for S\n")

            node_ptr += n_nodes

    print(f"  Written: {OUTPUT_FILE}")


# =====================================================================
# MAIN
# =====================================================================

def main():
    print("=" * 60)
    print("Generate bctides.in — Ishigaki Island (TPXO10)")
    print("=" * 60)

    if not os.path.exists(TPXO_DIR):
        print(f"ERROR: TPXO directory not found: {TPXO_DIR}")
        print("  Download TPXO10 Atlas v2 or update TPXO_DIR path.")
        sys.exit(1)

    # 1. Compute astronomical parameters
    print(f"\nSimulation start: {START_DATE} UTC")
    astro = compute_astronomical_params(START_DATE)
    print(f"  {'Const':>5} {'f':>8} {'V0+u':>10} {'omega':>14}")
    for c in CONSTITUENTS:
        freq = TIDAL_SPEED_DEG_HR[c] * np.pi / 180.0 / 3600.0
        print(f"  {c.upper():>5} {astro[c]['f']:>8.4f} "
              f"{astro[c]['V0u']:>10.2f} {freq:>14.6e}")

    # 2. Read boundary nodes
    hgrid = os.path.realpath(HGRID_FILE)
    segments, node_coords = read_open_boundaries(hgrid)

    all_bnd_nodes = []
    for seg in segments:
        all_bnd_nodes.extend(seg)
    bnd_lons = np.array([node_coords[n][0] for n in all_bnd_nodes])
    bnd_lats = np.array([node_coords[n][1] for n in all_bnd_nodes])
    print(f"  Boundary lon: [{bnd_lons.min():.4f}, {bnd_lons.max():.4f}]")
    print(f"  Boundary lat: [{bnd_lats.min():.4f}, {bnd_lats.max():.4f}]")

    # 3. Interpolate TPXO10
    print("\nInterpolating TPXO10 Atlas v2:")
    tpxo_results = {}
    for c in CONSTITUENTS:
        print(f"  {c.upper()}...", end=" ")
        result = interpolate_tpxo10(c, bnd_lons, bnd_lats)
        if result is None:
            print("FAILED")
            sys.exit(1)
        amp, phase = result
        tpxo_results[c] = (amp, phase)
        print(f"amp: [{amp.min():.4f}, {amp.max():.4f}] m, "
              f"phase: [{phase.min():.1f}, {phase.max():.1f}]")

    # 4. Write bctides.in
    write_bctides(segments, node_coords, astro, tpxo_results)

    print("\n" + "=" * 60)
    print("DONE.")
    print(f"  ntip={len(CONSTITUENTS)}, nbfr={len(CONSTITUENTS)}")
    print("  iettype=5 (tidal harmonics + subtidal from elev2D.th.nc)")
    print("  ifltype=-4 (velocity from uv3D.th.nc with nudging)")
    print("  itetype=4, isatype=4 (T/S from 3D.th.nc)")
    print("=" * 60)


if __name__ == '__main__':
    main()
