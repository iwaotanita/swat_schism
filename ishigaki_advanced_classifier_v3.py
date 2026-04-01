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
Ishigaki Island Advanced Crop Classifier V3 (Statistics-Aligned)
---------------------------------------------------------------
1. Integrates Q4 (Oct-Dec) data for late-season cycle detection.
2. Refines Sugarcane thresholds to match Ishigaki City stats.
3. Adds Fruit Trees (Mango) and improves Pasture detection.
4. Reflects more features from Che et al. (2024) - Zhanjiang Protocol.
"""

STAC_API = "https://planetarycomputer.microsoft.com/api/stac/v1"
COLLECTION = "sentinel-2-l2a"

def fetch_indices(bbox, date_range, output_prefix):
    print(f"Fetching Sentinel-2 for {date_range}...")
    catalog = pystac_client.Client.open(STAC_API, modifier=planetary_computer.sign_inplace)
    search = catalog.search(
        collections=[COLLECTION], bbox=bbox, datetime=date_range,
        query={"eo:cloud_cover": {"lt": 30}}, # Slightly higher cloud tolerance for Q4
        sortby=[{"field": "properties.eo:cloud_cover", "direction": "asc"}]
    )
    items = search.item_collection()
    if not items: return None
    
    item = items[0]
    assets = ["B02", "B03", "B04", "B08", "B11"]
    stack = stackstac.stack(item, assets=assets, bounds_latlon=bbox, epsg=32651).median(dim="time").squeeze()
    
    b02 = stack.sel(band="B02"); b03 = stack.sel(band="B03"); b04 = stack.sel(band="B04")
    b08 = stack.sel(band="B08"); b11 = stack.sel(band="B11")
    
    ndvi = (b08 - b04) / (b08 + b04)
    gndvi = (b08 - b03) / (b08 + b03)
    bsi = ((b11 + b04) - (b08 + b02)) / ((b11 + b04) + (b08 + b02))
    lswi = (b08 - b11) / (b08 + b11)
    
    indices = xr.concat([ndvi, gndvi, bsi, lswi], dim="band", coords='minimal', compat='override').assign_coords(band=["NDVI", "GNDVI", "BSI", "LSWI"])
    path = f"{output_prefix}.tif"
    indices.rio.to_raster(path)
    return path

def classify_v3(row):
    # Retrieve stats
    q1_ndvi = row.get('q1_ndvi', 0); q1_bsi = row.get('q1_bsi', 0)
    q2_ndvi = row.get('q2_ndvi', 0); q2_lswi = row.get('q2_lswi', 0)
    q3_ndvi = row.get('q3_ndvi', 0); q3_gndvi = row.get('q3_gndvi', 0)
    q4_ndvi = row.get('q4_ndvi', 0); q4_bsi = row.get('q4_bsi', 0)
    q3_23_bsi = row.get('q3_23_bsi', 0)

    # 1. Paddy Rice (水稲) - Refined LSWI threshold
    if q2_lswi > 0.38 and q2_ndvi < 0.4:
        return 'Paddy Rice (水稲)'

    # 2. Sugarcane Summer-plant (サトウキビ・夏植え)
    if q3_23_bsi > 0.15 and q3_gndvi > 0.5:
        return 'Sugarcane: Summer-plant (サトウキビ・夏植え)'

    # 3. Sugarcane Spring-plant (サトウキビ・春植え)
    if q1_bsi > 0.18 and q3_gndvi > 0.55:
        return 'Sugarcane: Spring-plant (サトウキビ・春植え)'

    # 4. Sugarcane Ratoon (サトウキビ・株出し) - Most common in Ishigaki
    # Harvested late Q4 or early Q1, recovers by Q2/Q3
    if (q1_bsi > 0.12 or q4_bsi > 0.12) and q3_gndvi > 0.55:
        return 'Sugarcane: Ratoon (サトウキビ・株出し)'
    
    # 5. General Sugarcane (Catch-all for missing cycles)
    if q3_gndvi > 0.62 and abs(q3_ndvi - q1_ndvi) > 0.15:
        return 'Sugarcane (サトウキビ・一般)'

    # 6. Pineapple (パイナップル) - Stable, low-to-mid NDVI
    if 0.3 < q3_ndvi < 0.6 and abs(q3_ndvi - q1_ndvi) < 0.1:
        return 'Pineapple (パイナップル)'

    # 7. Mango / Fruit Trees (マンゴー・果樹) 
    # Always Green, high NDVI, very little seasonal change
    if q1_ndvi > 0.65 and q3_ndvi > 0.7 and abs(q3_ndvi - q1_ndvi) < 0.05:
        return 'Fruit Trees / Mango (果樹・マンゴー)'

    # 8. Pasture (牧草地) - Persistent high NDVI but higher variability than trees
    if q1_ndvi > 0.55 and q3_ndvi > 0.65:
        return 'Pasture (牧草地)'

    # 9. Sweet Potato / Tobacco (紅芋・タバコ) - Sharp drop in Q4 or Q2
    if q3_ndvi > 0.7 and (q4_bsi > 0.15 or q2_lswi > 0.25):
        return 'Vegetables (紅芋・タバコ等)'

    return 'Other / Forest / Residential'

def run_v3_pipeline():
    BASE_DIR = "/mnt/c/Users/iwaot/Documents/pesticide/kakenhi_2025_Kodama_sensei/model/swat_plus/data/landuse"
    FUDE_SHP = os.path.join(BASE_DIR, "ishigaki_fude_2025.shp")
    bbox = [124.12, 24.35, 124.28, 24.50]
    
    periods = {
        'q3_23': "2023-07-01/2023-09-30",
        'q1_24': "2024-01-01/2024-03-31",
        'q2_24': "2024-04-01/2024-06-30",
        'q3_24': "2024-07-01/2024-09-30",
        'q4_24': "2024-10-01/2024-12-31" # NEW: Added Q4
    }
    
    raster_paths = {}
    for key, date in periods.items():
        path = os.path.join(BASE_DIR, f"indices_{key}.tif")
        if not os.path.exists(path):
            fetch_indices(bbox, date, os.path.join(BASE_DIR, f"indices_{key}"))
        raster_paths[key] = path

    gdf = gpd.read_file(FUDE_SHP).to_crs(epsg=32651)
    
    mapping = [
        ('q3_23_bsi', raster_paths['q3_23'], 3),
        ('q1_ndvi', raster_paths['q1_24'], 1), ('q1_bsi', raster_paths['q1_24'], 3),
        ('q2_ndvi', raster_paths['q2_24'], 1), ('q2_lswi', raster_paths['q2_24'], 4),
        ('q3_ndvi', raster_paths['q3_24'], 1), ('q3_gndvi', raster_paths['q3_24'], 2),
        ('q4_ndvi', raster_paths['q4_24'], 1), ('q4_bsi', raster_paths['q4_24'], 3),
    ]
    
    for col, path, band in mapping:
        print(f" Processing {col}...")
        stats = zonal_stats(gdf, path, band=band, stats=['mean'])
        gdf[col] = [x['mean'] for x in stats]
    
    gdf['crop_v3'] = gdf.apply(classify_v3, axis=1)
    out_path = os.path.join(BASE_DIR, "ishigaki_crops_v3_final.shp")
    gdf.to_file(out_path)
    print(f"V3 Success! Result: {out_path}")
    print("
Summary of V3 Classification:")
    print(gdf['crop_v3'].value_counts())

if __name__ == "__main__":
    run_v3_pipeline()
