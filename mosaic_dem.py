import os
import glob
import numpy as np
import rasterio
from rasterio.merge import merge
from rasterio.warp import calculate_default_transform, reproject, Resampling

"""
DEM Mosaic and Warp Script
--------------------------
Combines individual GeoTIFF tiles into a single master DEM
and reprojects to UTM Zone 51N (EPSG:32651).

Uses rasterio.merge directly (not rioxarray) to avoid sub-pixel
misalignment artifacts at tile boundaries.
"""

def mosaic_and_warp(input_dir, output_tif):
    tif_files = sorted(glob.glob(os.path.join(input_dir, "*.tif")))
    print(f"Mosaicking {len(tif_files)} files...")

    # 1. Merge in source CRS (EPSG:4326)
    # rasterio.merge preserves the tile grid exactly (no resampling)
    print("Merging tiles...")
    datasets = [rasterio.open(f) for f in tif_files]
    mosaic, out_transform = merge(datasets, nodata=np.nan)
    src_crs = datasets[0].crs
    for ds in datasets:
        ds.close()

    # 2. Reproject to UTM Zone 51N (EPSG:32651) at 5m resolution
    print("Reprojecting to UTM Zone 51N (EPSG:32651)...")
    dst_crs = "EPSG:32651"
    transform, width, height = calculate_default_transform(
        src_crs, dst_crs,
        mosaic.shape[2], mosaic.shape[1],
        *rasterio.transform.array_bounds(mosaic.shape[1], mosaic.shape[2], out_transform),
        resolution=5.0,
    )
    utm_data = np.full((1, height, width), np.nan, dtype=np.float32)
    reproject(
        source=mosaic,
        destination=utm_data,
        src_transform=out_transform,
        src_crs=src_crs,
        src_nodata=np.nan,
        dst_transform=transform,
        dst_crs=dst_crs,
        dst_nodata=np.nan,
        resampling=Resampling.bilinear,
    )

    # 3. Save
    print(f"Saving to {output_tif}...")
    with rasterio.open(
        output_tif, "w", driver="GTiff",
        height=height, width=width, count=1,
        dtype="float32", crs=dst_crs,
        transform=transform, nodata=np.nan,
        compress="deflate",
    ) as dst:
        dst.write(utm_data)
    print(f"Process complete. Result: {output_tif}")


if __name__ == "__main__":
    TIF_DIR = "/mnt/c/Users/iwaot/Documents/pesticide/kakenhi_2025_Kodama_sensei/model/swat_plus/data/dem/new_5m_tif_v3"
    FINAL_TIF = "/mnt/c/Users/iwaot/Documents/pesticide/kakenhi_2025_Kodama_sensei/model/swat_plus/data/dem/ishigaki_5m_utm51n.tif"

    mosaic_and_warp(TIF_DIR, FINAL_TIF)
