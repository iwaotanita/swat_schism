#!/usr/bin/env python3
"""
Convert ERA5 atmospheric data to SCHISM sflux format for Ishigaki.

Adapted from Solomon Islands process_era5_to_sflux.py.
Handles both single-file and split-file (instant/accum) ERA5 formats.

Input:  era5_atm_ishigaki_YYYY.nc  (from download_era5_ishigaki.py)
Output: sflux/sflux_air_1.0001.nc, sflux_prc_1.0001.nc, sflux_rad_1.0001.nc

Usage:
    python process_era5_to_sflux_ishigaki.py
"""

import os
import sys
import netCDF4 as nc
import numpy as np
from datetime import datetime

# =====================================================================
# CONFIGURATION
# =====================================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Simulation reference date (must match param.nml start)
BASE_DATE = '2024-01-01'

# Input file(s) — adjust filename as needed
ERA5_SINGLE = os.path.join(BASE_DIR, 'era5_atm_ishigaki_2024.nc')
# Alternative: split files from CDS ZIP
ERA5_INSTANT = os.path.join(BASE_DIR, 'data_stream-oper_stepType-instant.nc')
ERA5_ACCUM = os.path.join(BASE_DIR, 'data_stream-oper_stepType-accum.nc')

SFLUX_DIR = os.path.join(BASE_DIR, 'sflux')


# =====================================================================
# HELPER FUNCTIONS
# =====================================================================

def calc_specific_humidity(t2m_k, msl_pa, rh=0.8):
    """Estimate specific humidity from T2m and pressure assuming RH."""
    t2m_c = t2m_k - 273.15
    es = 6.112 * np.exp(17.67 * t2m_c / (t2m_c + 243.5))
    e = es * rh
    q = 0.622 * e / (msl_pa / 100.0 - 0.378 * e)
    return q


def process_accumulated_to_rate(data, time_days):
    """Convert ERA5 accumulated fields to instantaneous rates."""
    rate = np.zeros_like(data)
    time_sec = time_days * 86400.0
    if len(time_sec) > 1:
        dt = np.diff(time_sec)
        dt[dt <= 0] = 3600.0
        rate[1:] = np.diff(data, axis=0) / dt[:, np.newaxis, np.newaxis]
        rate[0] = rate[1]
    return np.maximum(0, rate)


def create_sflux_file(filename, time, lat, lon, vars_dict, base_date):
    """Create a SCHISM sflux NetCDF file."""
    ncout = nc.Dataset(filename, 'w', format='NETCDF3_CLASSIC')
    ncout.createDimension('time', None)
    ncout.createDimension('nx_grid', len(lon))
    ncout.createDimension('ny_grid', len(lat))

    tv = ncout.createVariable('time', 'f8', ('time',))
    tv.units = f'days since {base_date} 00:00:00'
    tv.base_date = [int(x) for x in base_date.split('-')] + [0]
    tv[:] = time

    lnv = ncout.createVariable('lon', 'f4', ('ny_grid', 'nx_grid'))
    ltv = ncout.createVariable('lat', 'f4', ('ny_grid', 'nx_grid'))
    lon_2d, lat_2d = np.meshgrid(lon, lat)
    lnv[:] = lon_2d
    ltv[:] = lat_2d

    for name, (data, units, long_name) in vars_dict.items():
        v = ncout.createVariable(name, 'f4', ('time', 'ny_grid', 'nx_grid'))
        v.units = units
        v.long_name = long_name
        v[:] = data
    ncout.close()


# =====================================================================
# MAIN
# =====================================================================

def main():
    print("=" * 60)
    print("ERA5 to SCHISM sflux — Ishigaki Island")
    print("=" * 60)

    os.makedirs(SFLUX_DIR, exist_ok=True)
    ref_time = datetime.strptime(BASE_DATE, '%Y-%m-%d')
    epoch = datetime(1970, 1, 1)
    offset_days = (ref_time - epoch).total_seconds() / 86400.0

    # Determine input format
    if os.path.exists(ERA5_SINGLE):
        print(f"Reading single ERA5 file: {ERA5_SINGLE}")
        ds = nc.Dataset(ERA5_SINGLE, 'r')

        # Time handling
        time_var = ds.variables.get('valid_time', ds.variables.get('time'))
        time_units = getattr(time_var, 'units', 'seconds since 1970-01-01')
        if 'seconds since 1970' in time_units:
            time_days = time_var[:] / 86400.0 - offset_days
        else:
            times = nc.num2date(time_var[:], time_units)
            time_days = np.array([
                (t - ref_time).total_seconds() / 86400.0 for t in times])

        lat = ds.variables['latitude'][:]
        lon = ds.variables['longitude'][:]

        u10 = ds.variables['u10'][:]
        v10 = ds.variables['v10'][:]
        msl = ds.variables['msl'][:]
        t2m = ds.variables['t2m'][:]

        if 'd2m' in ds.variables:
            d2m = ds.variables['d2m'][:]
            d2c = d2m - 273.15
            e_s = 6.112 * np.exp(17.67 * d2c / (d2c + 243.5))
            spfh = 0.622 * e_s / (msl / 100.0 - 0.378 * e_s)
        else:
            print("  Warning: d2m missing. Using 80% RH estimate.")
            spfh = calc_specific_humidity(t2m, msl, rh=0.8)

        tp = ds.variables['tp'][:] * 1000.0  # m to kg/m2
        ssrd = ds.variables['ssrd'][:]
        strd = ds.variables['strd'][:]
        ds.close()

        prate = process_accumulated_to_rate(tp, time_days)
        dswrf = process_accumulated_to_rate(ssrd, time_days)
        dlwrf = process_accumulated_to_rate(strd, time_days)

    elif os.path.exists(ERA5_INSTANT) and os.path.exists(ERA5_ACCUM):
        print(f"Reading split ERA5 files...")
        ds_i = nc.Dataset(ERA5_INSTANT, 'r')
        vtime = ds_i.variables['valid_time'][:]
        lat = ds_i.variables['latitude'][:]
        lon = ds_i.variables['longitude'][:]
        time_days = vtime / 86400.0 - offset_days

        u10 = ds_i.variables['u10'][:]
        v10 = ds_i.variables['v10'][:]
        msl = ds_i.variables['msl'][:]
        t2m = ds_i.variables['t2m'][:]

        if 'd2m' in ds_i.variables:
            d2m = ds_i.variables['d2m'][:]
            d2c = d2m - 273.15
            e_s = 6.112 * np.exp(17.67 * d2c / (d2c + 243.5))
            spfh = 0.622 * e_s / (msl / 100.0 - 0.378 * e_s)
        else:
            spfh = calc_specific_humidity(t2m, msl, rh=0.8)
        ds_i.close()

        ds_a = nc.Dataset(ERA5_ACCUM, 'r')
        tp = ds_a.variables['tp'][:] * 1000.0
        ssrd = ds_a.variables['ssrd'][:]
        strd = ds_a.variables['strd'][:]
        ds_a.close()

        prate = process_accumulated_to_rate(tp, time_days)
        dswrf = process_accumulated_to_rate(ssrd, time_days)
        dlwrf = process_accumulated_to_rate(strd, time_days)
    else:
        print(f"ERROR: ERA5 data not found.")
        print(f"  Expected: {ERA5_SINGLE}")
        print(f"  Or split: {ERA5_INSTANT} + {ERA5_ACCUM}")
        print(f"  Run download_era5_ishigaki.py first.")
        sys.exit(1)

    # Create sflux files
    print(f"\nTime range: {time_days.min():.2f} to {time_days.max():.2f} days "
          f"since {BASE_DATE}")
    print(f"Grid: {len(lat)} x {len(lon)}")

    air_file = os.path.join(SFLUX_DIR, 'sflux_air_1.0001.nc')
    prc_file = os.path.join(SFLUX_DIR, 'sflux_prc_1.0001.nc')
    rad_file = os.path.join(SFLUX_DIR, 'sflux_rad_1.0001.nc')

    print(f"Writing {air_file}...")
    create_sflux_file(air_file, time_days, lat, lon, {
        'prmsl': (msl, 'Pa', 'Pressure MSL'),
        'stmp': (t2m, 'K', 'Surface Temp'),
        'spfh': (spfh, '1', 'Specific Humidity'),
        'uwind': (u10, 'm/s', 'U Wind'),
        'vwind': (v10, 'm/s', 'V Wind'),
    }, BASE_DATE)

    print(f"Writing {prc_file}...")
    create_sflux_file(prc_file, time_days, lat, lon, {
        'prate': (prate, 'kg/m^2/s', 'Precip Rate'),
    }, BASE_DATE)

    print(f"Writing {rad_file}...")
    create_sflux_file(rad_file, time_days, lat, lon, {
        'dlwrf': (dlwrf, 'W/m^2', 'Downward Longwave'),
        'dswrf': (dswrf, 'W/m^2', 'Downward Shortwave'),
    }, BASE_DATE)

    # sflux_inputs.txt
    inputs_file = os.path.join(SFLUX_DIR, 'sflux_inputs.txt')
    with open(inputs_file, 'w') as f:
        f.write("&sflux_inputs\n")
        f.write("  air_1_relative_weight = 1.0,\n")
        f.write("  air_1_max_window_hours = 1000,\n")
        f.write("  air_1_fail_if_missing = .true.,\n")
        f.write("/\n")
    print(f"Written: {inputs_file}")

    print("\n" + "=" * 60)
    print("SFLUX CONVERSION COMPLETE")
    print("=" * 60)


if __name__ == '__main__':
    main()
