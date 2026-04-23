"""
Convert JPGIS (FG-GML) 5 m DEM XML tiles to GeoTIFF — v3.

Fixes the v2 bug: `<gml:startPoint>` was ignored, causing tuple values to be
placed at grid index (0, 0) instead of at (startPoint_x, startPoint_y). For
coastal tiles where startPoint ≠ (0, 0) this shifts the data by up to tens
of pixels, producing fragmented-island + floating-panel artefacts after
mosaic.

JPGIS/FG-GML DEM conventions applied here:
  • <gml:lowerCorner>lat lon</gml:lowerCorner>   (SW corner, JGD2011/2024)
  • <gml:upperCorner>lat lon</gml:upperCorner>   (NE corner)
  • Grid origin (0, 0) is the NW corner. y (row) increases southward.
  • <gml:high> gives (cols-1, rows-1).
  • Data tuples are packed row-major starting at (startPoint_x, startPoint_y),
    advancing +x (east) within a row and wrapping to the next row (south)
    when the east edge is reached. sequenceRule "+x-y" just formalises this.
  • Cells before startPoint and after the last tuple are left as nodata.
  • Each tuple is "ラベル,値". Value -9999 (or label "データなし") → nodata.

CRS of output: EPSG:4326 (lat/lon). Bounds computed strictly from
lowerCorner / upperCorner. The subsequent mosaic_dem.py step reprojects to
EPSG:32651 (UTM 51N).
"""

from __future__ import annotations

import glob
import os
import xml.etree.ElementTree as ET

import numpy as np
import rasterio
from rasterio.transform import from_origin

NS = {"gml": "http://www.opengis.net/gml/3.2"}


def parse_xml_dem(xml_path: str) -> tuple[np.ndarray, rasterio.Affine]:
    tree = ET.parse(xml_path)
    root = tree.getroot()

    lower = root.find(".//gml:lowerCorner", NS).text.split()
    upper = root.find(".//gml:upperCorner", NS).text.split()
    lat_min, lon_min = float(lower[0]), float(lower[1])
    lat_max, lon_max = float(upper[0]), float(upper[1])

    high = root.find(".//gml:high", NS).text.split()
    cols = int(high[0]) + 1
    rows = int(high[1]) + 1

    sp_el = root.find(".//gml:startPoint", NS)
    if sp_el is not None and sp_el.text and sp_el.text.strip():
        sx, sy = sp_el.text.split()
        start_col, start_row = int(sx), int(sy)
    else:
        start_col, start_row = 0, 0

    tl_el = root.find(".//gml:tupleList", NS)
    tuple_text = tl_el.text if tl_el is not None and tl_el.text else ""
    lines = [ln.strip() for ln in tuple_text.strip().splitlines() if "," in ln]

    data = np.full((rows, cols), np.nan, dtype=np.float32)
    flat = start_row * cols + start_col
    limit = rows * cols
    for line in lines:
        if flat >= limit:
            break
        parts = line.split(",", 1)
        val_str = parts[1].strip() if len(parts) == 2 else ""
        try:
            val = float(val_str)
            if val > -9000:
                r = flat // cols
                c = flat % cols
                data[r, c] = val
        except ValueError:
            pass
        flat += 1

    res_x = (lon_max - lon_min) / cols
    res_y = (lat_max - lat_min) / rows
    transform = from_origin(lon_min, lat_max, res_x, res_y)
    return data, transform


def run_conversion(input_dir: str, output_dir: str) -> None:
    os.makedirs(output_dir, exist_ok=True)
    xml_files = sorted(
        f for f in glob.glob(os.path.join(input_dir, "*.xml")) if "fmdid" not in f
    )
    print(f"Converting {len(xml_files)} JPGIS DEM panels...")
    n_ok = 0
    n_bad = 0
    for xml_path in xml_files:
        try:
            data, transform = parse_xml_dem(xml_path)
            base = os.path.basename(xml_path).replace(".xml", ".tif")
            out_path = os.path.join(output_dir, base)
            with rasterio.open(
                out_path, "w", driver="GTiff",
                height=data.shape[0], width=data.shape[1],
                count=1, dtype="float32",
                crs="EPSG:4326",
                transform=transform,
                nodata=np.nan,
                compress="deflate",
            ) as dst:
                dst.write(data, 1)
            n_ok += 1
        except Exception as e:
            n_bad += 1
            print(f"  FAIL {os.path.basename(xml_path)}: {e}")
    print(f"Done. {n_ok} ok, {n_bad} failed.")


if __name__ == "__main__":
    RAW = "/mnt/c/Users/iwaot/Documents/pesticide/kakenhi_2025_Kodama_sensei/model/swat_plus/data/dem/new_5m_raw"
    OUT = "/mnt/c/Users/iwaot/Documents/pesticide/kakenhi_2025_Kodama_sensei/model/swat_plus/data/dem/new_5m_tif_v3"
    run_conversion(RAW, OUT)
