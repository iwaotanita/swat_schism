#!/usr/bin/env python3
"""
Convert GLORYS12V1 ocean reanalysis to SCHISM boundary forcing for Ishigaki.

Adapted from Solomon Islands process_glorys_to_boundary.py.

Input:  glorys12v1_ishigaki_YYYY.nc  (from download_glorys_ishigaki.sh)
        ../mesh/hgrid.gr3            (open boundary nodes)
Output: elev2D.th.nc, TEM_3D.th.nc, SAL_3D.th.nc, uv3D.th.nc

Usage:
    python process_glorys_to_boundary_ishigaki.py
"""

import os
import sys
import netCDF4 as nc
import numpy as np
from datetime import datetime
from scipy.interpolate import griddata

# =====================================================================
# CONFIGURATION
# =====================================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
GLORYS_FILE = os.path.join(BASE_DIR, 'glorys12v1_ishigaki_2024.nc')
HGRID_FILE = os.path.join(BASE_DIR, '..', 'mesh', 'hgrid.gr3')

# Reference time (must match param.nml and bctides.in)
REF_DATE = datetime(2024, 1, 1, 0, 0, 0)

# Climatological defaults for Ishigaki (subtropical)
DEFAULT_TEMP = 26.0  # deg C
DEFAULT_SALT = 34.5  # PSU


# =====================================================================
# HELPER FUNCTIONS
# =====================================================================

def read_open_boundary_info(hgrid_file):
    """Read open boundary node IDs and coordinates from hgrid.gr3."""
    print(f"Reading open boundaries from {hgrid_file}...")
    with open(hgrid_file, 'r') as f:
        f.readline()  # header
        line = f.readline().split()
        ne, nn = int(line[0]), int(line[1])

        node_coords = {}
        for _ in range(nn):
            parts = f.readline().split()
            nid = int(parts[0])
            node_coords[nid] = (float(parts[1]), float(parts[2]), float(parts[3]))

        for _ in range(ne):
            f.readline()

        line = f.readline()
        n_open = int(line.split()[0])
        f.readline()  # total nodes

        boundary_nodes = []
        for _ in range(n_open):
            n_nodes = int(f.readline().split()[0])
            for _ in range(n_nodes):
                boundary_nodes.append(int(f.readline().strip()))

    print(f"  {n_open} open boundaries, {len(boundary_nodes)} total nodes")
    return boundary_nodes, node_coords


def get_valid_mask(data_2d):
    """Get mask of valid (non-masked, non-NaN) ocean data points."""
    flat = np.asarray(data_2d).ravel()
    valid = np.isfinite(flat) & (np.abs(flat) < 1e4)
    if hasattr(data_2d, 'mask'):
        mask_flat = (np.asarray(data_2d.mask).ravel()
                     if np.ndim(data_2d.mask) > 0
                     else np.full(flat.shape, data_2d.mask))
        valid &= ~mask_flat
    return valid


def interpolate_2stage(points, values, targets, fallback):
    """Linear interpolation with nearest-neighbor fallback."""
    result = griddata(points, values, targets, method='linear')
    nan_mask = np.isnan(result)
    if np.any(nan_mask):
        result_nn = griddata(points, values, targets, method='nearest')
        result[nan_mask] = result_nn[nan_mask]
    still_nan = np.isnan(result)
    if np.any(still_nan):
        result[still_nan] = fallback
    return result


# =====================================================================
# INTERPOLATION
# =====================================================================

def interpolate_glorys_to_boundary(glorys_file, boundary_nodes, node_coords):
    """Interpolate GLORYS fields to open boundary nodes."""
    print(f"\nReading GLORYS data from {glorys_file}...")
    ds = nc.Dataset(glorys_file, 'r')

    glorys_lon = ds.variables['longitude'][:]
    glorys_lat = ds.variables['latitude'][:]
    glorys_depth = ds.variables['depth'][:]

    time_var = ds.variables['time']
    time_values = nc.num2date(
        time_var[:], units=time_var.units,
        calendar=getattr(time_var, 'calendar', 'standard'))
    time_days = np.array([
        (t - REF_DATE).total_seconds() / 86400.0 for t in time_values])

    zos = ds.variables['zos'][:]
    thetao = ds.variables['thetao'][:]
    so = ds.variables['so'][:]
    uo = ds.variables['uo'][:]
    vo = ds.variables['vo'][:]
    ds.close()

    bnd_lons = np.array([node_coords[nid][0] for nid in boundary_nodes])
    bnd_lats = np.array([node_coords[nid][1] for nid in boundary_nodes])
    bnd_targets = (bnd_lons, bnd_lats)

    n_bnd = len(boundary_nodes)
    n_time = len(time_days)
    n_lev = len(glorys_depth)

    glorys_lon_2d, glorys_lat_2d = np.meshgrid(glorys_lon, glorys_lat)
    glorys_points = np.column_stack(
        (glorys_lon_2d.ravel(), glorys_lat_2d.ravel()))

    zos_bnd = np.zeros((n_time, n_bnd))
    thetao_bnd = np.zeros((n_time, n_lev, n_bnd))
    so_bnd = np.zeros((n_time, n_lev, n_bnd))
    uo_bnd = np.zeros((n_time, n_lev, n_bnd))
    vo_bnd = np.zeros((n_time, n_lev, n_bnd))

    print(f"  Time steps: {n_time}, Depth levels: {n_lev}, "
          f"Boundary nodes: {n_bnd}")

    fill_count = 0
    for t in range(n_time):
        if (t + 1) % 30 == 0 or t == 0:
            print(f"  Processing time step {t + 1}/{n_time}...")

        valid_2d = get_valid_mask(zos[t])
        if np.any(valid_2d):
            zos_bnd[t] = interpolate_2stage(
                glorys_points[valid_2d],
                np.asarray(zos[t]).ravel()[valid_2d],
                bnd_targets, 0.0)

        for k in range(n_lev):
            valid_t = get_valid_mask(thetao[t, k])
            valid_s = get_valid_mask(so[t, k])
            valid_u = get_valid_mask(uo[t, k])
            valid_v = get_valid_mask(vo[t, k])

            if np.any(valid_t):
                thetao_bnd[t, k] = interpolate_2stage(
                    glorys_points[valid_t],
                    np.asarray(thetao[t, k]).ravel()[valid_t],
                    bnd_targets, DEFAULT_TEMP)
            else:
                thetao_bnd[t, k] = DEFAULT_TEMP
                fill_count += 1

            if np.any(valid_s):
                so_bnd[t, k] = interpolate_2stage(
                    glorys_points[valid_s],
                    np.asarray(so[t, k]).ravel()[valid_s],
                    bnd_targets, DEFAULT_SALT)
            else:
                so_bnd[t, k] = DEFAULT_SALT
                fill_count += 1

            if np.any(valid_u):
                uo_bnd[t, k] = interpolate_2stage(
                    glorys_points[valid_u],
                    np.asarray(uo[t, k]).ravel()[valid_u],
                    bnd_targets, 0.0)
            if np.any(valid_v):
                vo_bnd[t, k] = interpolate_2stage(
                    glorys_points[valid_v],
                    np.asarray(vo[t, k]).ravel()[valid_v],
                    bnd_targets, 0.0)

    if fill_count > 0:
        print(f"  Warning: {fill_count} depth levels filled with defaults")

    # Sanity check
    for name, arr, lo, hi in [
            ('temperature', thetao_bnd, -2, 40),
            ('salinity', so_bnd, 0, 42),
            ('u-velocity', uo_bnd, -5, 5),
            ('v-velocity', vo_bnd, -5, 5)]:
        bad = np.sum((arr < lo) | (arr > hi))
        if bad > 0:
            print(f"  ERROR: {bad} out-of-range values in {name}")
        else:
            print(f"  OK: {name} [{arr.min():.2f}, {arr.max():.2f}]")

    return {
        'zos': zos_bnd, 'thetao': thetao_bnd, 'so': so_bnd,
        'uo': uo_bnd, 'vo': vo_bnd,
        'time': time_days, 'depths': glorys_depth,
        'boundary_nodes': boundary_nodes,
    }


# =====================================================================
# NETCDF OUTPUT
# =====================================================================

def write_elev2D_th(filename, time, boundary_nodes, zos):
    """Write 2D elevation time history."""
    ncout = nc.Dataset(filename, 'w', format='NETCDF3_CLASSIC')
    ncout.createDimension('time', None)
    ncout.createDimension('nOpenBndNodes', len(boundary_nodes))
    tv = ncout.createVariable('time', 'f8', ('time',))
    tv.units = f'days since {REF_DATE.strftime("%Y-%m-%d")} 00:00:00'
    tv[:] = time
    ev = ncout.createVariable('time_series', 'f4', ('time', 'nOpenBndNodes'))
    ev[:] = zos
    ncout.close()


def write_3D_th(filename, time, boundary_nodes, depths, data_3d, var_name):
    """Write 3D time history (temperature, salinity)."""
    ncout = nc.Dataset(filename, 'w', format='NETCDF3_CLASSIC')
    n_time, n_lev, n_node = data_3d.shape
    ncout.createDimension('time', None)
    ncout.createDimension('nOpenBndNodes', n_node)
    ncout.createDimension('nLevels', n_lev)
    tv = ncout.createVariable('time', 'f8', ('time',))
    tv.units = f'days since {REF_DATE.strftime("%Y-%m-%d")} 00:00:00'
    tv[:] = time
    dv = ncout.createVariable('depth', 'f4', ('nLevels',))
    dv[:] = depths
    vv = ncout.createVariable(var_name, 'f4',
                              ('time', 'nLevels', 'nOpenBndNodes'))
    vv[:] = data_3d
    ncout.close()


# =====================================================================
# MAIN
# =====================================================================

def main():
    print("=" * 60)
    print("GLORYS12V1 to SCHISM Boundary — Ishigaki Island")
    print("=" * 60)

    if not os.path.exists(GLORYS_FILE):
        print(f"ERROR: {GLORYS_FILE} not found.")
        print("  Run download_glorys_ishigaki.sh first.")
        sys.exit(1)

    boundary_nodes, node_coords = read_open_boundary_info(
        os.path.realpath(HGRID_FILE))
    data = interpolate_glorys_to_boundary(
        GLORYS_FILE, boundary_nodes, node_coords)

    print("\nWriting boundary forcing files...")

    elev_file = os.path.join(BASE_DIR, 'elev2D.th.nc')
    write_elev2D_th(elev_file, data['time'], boundary_nodes, data['zos'])
    print(f"  {elev_file}")

    tem_file = os.path.join(BASE_DIR, 'TEM_3D.th.nc')
    write_3D_th(tem_file, data['time'], boundary_nodes,
                data['depths'], data['thetao'], 'temperature')
    print(f"  {tem_file}")

    sal_file = os.path.join(BASE_DIR, 'SAL_3D.th.nc')
    write_3D_th(sal_file, data['time'], boundary_nodes,
                data['depths'], data['so'], 'salinity')
    print(f"  {sal_file}")

    uv_file = os.path.join(BASE_DIR, 'uv3D.th.nc')
    ncout = nc.Dataset(uv_file, 'w', format='NETCDF3_CLASSIC')
    ncout.createDimension('time', None)
    ncout.createDimension('nOpenBndNodes', len(boundary_nodes))
    ncout.createDimension('nLevels', len(data['depths']))
    ncout.createDimension('nComponents', 2)
    tv = ncout.createVariable('time', 'f8', ('time',))
    tv.units = f'days since {REF_DATE.strftime("%Y-%m-%d")} 00:00:00'
    tv[:] = data['time']
    dv = ncout.createVariable('depth', 'f4', ('nLevels',))
    dv[:] = data['depths']
    vv = ncout.createVariable('velocity', 'f4',
                              ('time', 'nLevels', 'nOpenBndNodes',
                               'nComponents'))
    vv[:, :, :, 0] = data['uo']
    vv[:, :, :, 1] = data['vo']
    ncout.close()
    print(f"  {uv_file}")

    print("\n" + "=" * 60)
    print("GLORYS BOUNDARY FORCING COMPLETE")
    print("=" * 60)


if __name__ == '__main__':
    main()
