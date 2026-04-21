#!/bin/bash
# Download GLORYS12V1 ocean reanalysis for Ishigaki SCHISM boundary forcing.
#
# Adapted from Solomon Islands download_glorys_2025_feb.sh.
#
# Variables: thetao (T), so (S), uo (u), vo (v), zos (SSH)
# Domain: 123.0-125.5E, 23.5-25.5N (Ishigaki + buffer)
# Period: Full year 2024 (adjust as needed)
#
# Requirements:
#   pip install copernicusmarine
#   Copernicus Marine credentials (login via: copernicusmarine login)
#
# Usage:
#   bash download_glorys_ishigaki.sh

set -e

# Domain (same as ERA5 for consistency)
LON_MIN=123.0
LON_MAX=125.5
LAT_MIN=23.5
LAT_MAX=25.5

# Period
START_DATE="2024-01-01"
END_DATE="2024-12-31"

# Output
OUTPUT_FILE="glorys12v1_ishigaki_2024.nc"

echo "============================================================"
echo "Download GLORYS12V1 for Ishigaki Island"
echo "============================================================"
echo "Domain: ${LON_MIN}-${LON_MAX}E, ${LAT_MIN}-${LAT_MAX}N"
echo "Period: ${START_DATE} to ${END_DATE}"
echo "Output: ${OUTPUT_FILE}"
echo ""

copernicusmarine subset \
    --dataset-id cmems_mod_glo_phy_my_0.083deg_P1D-m \
    --variable thetao \
    --variable so \
    --variable uo \
    --variable vo \
    --variable zos \
    --minimum-longitude ${LON_MIN} \
    --maximum-longitude ${LON_MAX} \
    --minimum-latitude ${LAT_MIN} \
    --maximum-latitude ${LAT_MAX} \
    --start-datetime "${START_DATE}T00:00:00" \
    --end-datetime "${END_DATE}T23:59:59" \
    --output-filename ${OUTPUT_FILE} \
    --force-download

echo ""
echo "Done: ${OUTPUT_FILE}"
echo "Next: python process_glorys_to_boundary_ishigaki.py"
