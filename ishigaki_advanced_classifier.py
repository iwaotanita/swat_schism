import os
import pystac_client
import stackstac
import xarray as xr
import rioxarray
import geopandas as gpd
import pandas as pd
import numpy as np
from rasterstats import zonal_stats
import planetary_computer

"""
Ishigaki Island Advanced Crop & Cycle Classifier (STAC-based) - Signed Version
------------------------------------------------------------
Detailed classification based on 2-year phenology (2023-2024).
Targets: Sugarcane cycles (Ratoon, Summer-plant, Spring-plant), 
         Pineapple, Paddy (Double-cropping), Pasture, and Sweet Potato.
"""

STAC_API = "https://planetarycomputer.microsoft.com/api/stac/v1"
COLLECTION = "sentinel-2-l2a"

def fetch_indices(bbox, date_range, output_prefix):
    print(f"Fetching Sentinel-2 for {date_range}...")
    catalog = pystac_client.Client.open(STAC_API, modifier=planetary_computer.sign_inplace)
    
    search = catalog.search(
        collections=[COLLECTION], bbox=bbox, datetime=date_range,
        query={"eo:cloud_cover": {"lt": 25}},
        sortby=[{"field": "properties.eo:cloud_cover", "direction": "asc"}]
    )
    items = search.item_collection()
    if not items: 
        print(f"No items found for {date_range}")
        return None
    
    item = items[0]
    assets = ["B02", "B03", "B04", "B08", "B11"]
    
    # Use planetary_computer.sign(item) explicitly if needed, but modifier handles it
    stack = stackstac.stack(item, assets=assets, bounds_latlon=bbox, epsg=32651).median(dim="time").squeeze()
    
    # Indices using asset names
    b02 = stack.sel(band="B02")
    b03 = stack.sel(band="B03")
    b04 = stack.sel(band="B04")
    b08 = stack.sel(band="B08")
    b11 = stack.sel(band="B11")
    
    ndvi = (b08 - b04) / (b08 + b04)
    gndvi = (b08 - b03) / (b08 + b03)
    bsi = ((b11 + b04) - (b08 + b02)) / ((b11 + b04) + (b08 + b02))
    lswi = (b08 - b11) / (b08 + b11)
    
    # Fix: Use coords='minimal' and compat='override' to avoid ValueError: 'gsd' not present in all datasets
    indices = xr.concat([ndvi, gndvi, bsi, lswi], dim="band", coords='minimal', compat='override').assign_coords(band=["NDVI", "GNDVI", "BSI", "LSWI"])
    
    path = f"{output_prefix}.tif"
    print(f"Saving raster to {path}...")
    indices.rio.to_raster(path)
    return path

def classify_advanced(row):
    # Retrieve stats (Mean values for each period)
    q1_24_ndvi = row.get('q1_24_ndvi', 0); q1_24_bsi = row.get('q1_24_bsi', 0)
    q2_24_lswi = row.get('q2_24_lswi', 0); q2_24_ndvi = row.get('q2_24_ndvi', 0)
    q3_24_ndvi = row.get('q3_24_ndvi', 0); q3_24_gndvi = row.get('q3_24_gndvi', 0)
    q3_23_bsi = row.get('q3_23_bsi', 0)

    # Thresholds (Ishihara et al. 2014 & Local expertise)
    # 1. Paddy Rice - High LSWI during flooding
    if q2_24_lswi > 0.35 and q2_24_ndvi < 0.45:
        return 'Paddy Rice (水稲)'

    # 2. Sugarcane Summer-plant
    if q3_23_bsi > 0.18 and q3_24_gndvi > 0.55:
        return 'Sugarcane: Summer-plant (サトウキビ・夏植え)'

    # 3. Sugarcane Spring-plant
    if q1_24_bsi > 0.22 and q3_24_gndvi > 0.6:
        return 'Sugarcane: Spring-plant (サトウキビ・春植え)'

    # 4. Sugarcane Ratoon
    if q1_24_bsi > 0.15 and q2_24_ndvi > 0.45 and q3_24_gndvi > 0.6:
        return 'Sugarcane: Ratoon (サトウキビ・株出し)'

    # 5. Pineapple
    if 0.35 < q3_24_ndvi < 0.6 and abs(q3_24_ndvi - q1_24_ndvi) < 0.15:
        return 'Pineapple (パイナップル)'

    # 6. Sweet Potato
    if q3_24_ndvi > 0.7 and q2_24_ndvi < 0.5:
        return 'Sweet Potato (紅芋)'

    # 7. Pasture
    if q1_24_ndvi > 0.6 and q3_24_ndvi > 0.7:
        return 'Pasture (牧草地)'

    return 'Other / Unknown'

def run_advanced_pipeline():
    BASE_DIR = "/mnt/c/Users/iwaot/Documents/pesticide/kakenhi_2025_Kodama_sensei/model/swat_plus/data/landuse"
    FUDE_SHP = os.path.join(BASE_DIR, "ishigaki_fude_2025.shp")
    
    # Ishigaki Central Agricultural Area BBox
    bbox = [124.12, 24.35, 124.28, 24.50] 
    
    periods = {
        'q3_23': "2023-07-01/2023-09-30",
        'q1_24': "2024-01-01/2024-03-31",
        'q2_24': "2024-04-01/2024-06-30",
        'q3_24': "2024-07-01/2024-09-30"
    }
    
    raster_paths = {}
    for key, date in periods.items():
        path = os.path.join(BASE_DIR, f"indices_{key}.tif")
        if not os.path.exists(path):
            fetch_indices(bbox, date, os.path.join(BASE_DIR, f"indices_{key}"))
        raster_paths[key] = path

    print("Loading field polygons...")
    gdf = gpd.read_file(FUDE_SHP)
    
    # Reproject to UTM Zone 51N (matches raster)
    gdf = gdf.to_crs(epsg=32651)
    
    print("Extracting multi-temporal statistics...")
    # Band mapping: 1:NDVI, 2:GNDVI, 3:BSI, 4:LSWI
    mapping = [
        ('q3_23_bsi', raster_paths['q3_23'], 3),
        ('q1_24_ndvi', raster_paths['q1_24'], 1),
        ('q1_24_bsi', raster_paths['q1_24'], 3),
        ('q2_24_ndvi', raster_paths['q2_24'], 1),
        ('q2_24_lswi', raster_paths['q2_24'], 4),
        ('q3_24_ndvi', raster_paths['q3_24'], 1),
        ('q3_24_gndvi', raster_paths['q3_24'], 2),
    ]
    
    for col, path, band in mapping:
        if os.path.exists(path):
            print(f" Processing {col}...")
            stats = zonal_stats(gdf, path, band=band, stats=['mean'])
            gdf[col] = [x['mean'] for x in stats]
        else:
            print(f" Warning: Raster missing for {col}")
            gdf[col] = 0
    
    print("Applying Advanced Classification...")
    gdf['crop_detail'] = gdf.apply(classify_advanced, axis=1)
    
    out_path = os.path.join(BASE_DIR, "ishigaki_detailed_crops_2024.shp")
    gdf.to_file(out_path)
    print(f"Success! Detailed classification saved to: {out_path}")

if __name__ == "__main__":
    run_advanced_pipeline()
