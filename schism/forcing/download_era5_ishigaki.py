#!/usr/bin/env python3
"""
Download ERA5 reanalysis data for Ishigaki SCHISM surface forcing.

Adapted from Solomon Islands download_era5.py.

Downloads from CDS (Climate Data Store) via ecmwf-data-stores client:
- Single levels (atmosphere) hourly: u10, v10, msl, t2m, tp, ssrd, strd, d2m
- Single levels (waves) hourly: swh, mwp, mwd (for future wave coupling)

Domain: 23.5-25.5N, 123.0-125.5E (Ishigaki + buffer)
Period: Adjust YEAR/MONTHS as needed

Requirements:
    pip install ecmwf-opendata  # or: pip install cdsapi
    CDS API key in ~/.cdsapirc or ~/.ecmwfdatastoresrc

Usage:
    python download_era5_ishigaki.py
"""

import logging
from ecmwf.datastores import Client

logging.basicConfig(level="INFO")
client = Client()

# =====================================================================
# CONFIGURATION
# =====================================================================
YEAR = "2024"
MONTHS = [f"{m:02d}" for m in range(1, 13)]  # full year
DAYS = [f"{d:02d}" for d in range(1, 32)]
TIMES = [f"{h:02d}:00" for h in range(24)]

# Ishigaki domain with buffer for interpolation
# [North, West, South, East]
AREA = [25.5, 123.0, 23.5, 125.5]

# =====================================================================
# 1) ERA5 single levels (atmosphere)
# =====================================================================
print("=" * 60)
print("Downloading ERA5 atmospheric variables for Ishigaki")
print(f"  Year: {YEAR}, Domain: {AREA}")
print("=" * 60)

atm_variables = [
    "10m_u_component_of_wind",
    "10m_v_component_of_wind",
    "mean_sea_level_pressure",
    "2m_temperature",
    "total_precipitation",
    "surface_solar_radiation_downwards",
    "surface_thermal_radiation_downwards",
    "2m_dewpoint_temperature",
]

atm_request = {
    "product_type": ["reanalysis"],
    "variable": atm_variables,
    "year": [YEAR],
    "month": MONTHS,
    "day": DAYS,
    "time": TIMES,
    "area": AREA,
    "data_format": "netcdf",
    "download_format": "unarchived",
}

client.retrieve(
    "reanalysis-era5-single-levels",
    atm_request,
    target=f"era5_atm_ishigaki_{YEAR}.nc"
)

print(f"\nAtmospheric data saved: era5_atm_ishigaki_{YEAR}.nc")

# =====================================================================
# 2) ERA5 single levels (waves) — for future wave coupling
# =====================================================================
print("\nDownloading ERA5 wave variables...")

wave_variables = [
    "significant_height_of_combined_wind_waves_and_swell",
    "mean_wave_period",
    "mean_wave_direction",
]

wave_request = {
    "product_type": ["reanalysis"],
    "variable": wave_variables,
    "year": [YEAR],
    "month": MONTHS,
    "day": DAYS,
    "time": TIMES,
    "area": AREA,
    "data_format": "netcdf",
    "download_format": "unarchived",
}

client.retrieve(
    "reanalysis-era5-single-levels",
    wave_request,
    target=f"era5_wave_ishigaki_{YEAR}.nc"
)

print(f"Wave data saved: era5_wave_ishigaki_{YEAR}.nc")
print("\nDone. Next: process_era5_to_sflux_ishigaki.py")
