import os
import pystac_client
import stackstac
import xarray as xr
import rioxarray
import geopandas as gpd
import pandas as pd
import numpy as np
from rasterstats import zonal_stats

"""
Ishigaki Island CLI Crop Classifier (STAC-based)
-----------------------------------------------
This script uses STAC API to find and process Sentinel-2 data directly.
No GEE account or web browser required.
"""

# STAC API URL (Microsoft Planetary Computer or Element84)
STAC_API = "https://planetarycomputer.microsoft.com/api/stac/v1"
COLLECTION = "sentinel-2-l2a"

def fetch_sentinel_indices(bbox, date_range, output_path):
    print(f"Searching for Sentinel-2 scenes in {date_range}...")
    catalog = pystac_client.Client.open(STAC_API)
    
    search = catalog.search(
        collections=[COLLECTION],
        bbox=bbox,
        datetime=date_range,
        query={"eo:cloud_cover": {"lt": 20}},
        sortby=[{"field": "properties.eo:cloud_cover", "direction": "asc"}]
    )
    
    items = search.item_collection()
    if len(items) == 0:
        raise Exception(f"No clear scenes found for {date_range}")
    
    # Pick the clearest one
    selected_item = items[0]
    print(f"Selected scene: {selected_item.id} (Cloud: {selected_item.properties['eo:cloud_cover']}%)")
    
    # Define assets to download (B2, B3, B4, B8, B11)
    # Band mapping for Planetary Computer
    assets = ["B02", "B03", "B04", "B08", "B11"]
    
    # Load into xarray via stackstac (uses Dask for lazy loading)
    stack = stackstac.stack(selected_item, assets=assets, bounds_latlon=bbox, epsg=32651) # UTM Zone 51N
    
    # Calculate Indices
    print("Calculating Indices...")
    # Band indices: B02:0, B03:1, B04:2, B08:3, B11:4
    b2 = stack.sel(band="B02")
    b3 = stack.sel(band="B03")
    b4 = stack.sel(band="B04")
    b8 = stack.sel(band="B08")
    b11 = stack.sel(band="B11")
    
    ndvi = (b8 - b4) / (b8 + b4)
    gndvi = (b8 - b3) / (b8 + b3)
    bsi = ((b11 + b4) - (b8 + b2)) / ((b11 + b4) + (b8 + b2))
    
    indices = xr.concat([ndvi, gndvi, bsi], dim="band").assign_coords(band=["NDVI", "GNDVI", "BSI"])
    
    # Compute and Save (Median if we had multiple items, but here we use the clearest single scene)
    print(f"Saving raster to {output_path}...")
    indices_median = indices.median(dim="time").squeeze()
    indices_median.rio.to_raster(output_path)

def classify_row(row):
    q1_ndvi = row.get('q1_ndvi', 0)
    q3_ndvi = row.get('q3_ndvi', 0)
    q1_bsi = row.get('q1_bsi', 0)
    q3_gndvi = row.get('q3_gndvi', 0)
    
    if q1_bsi > 0.15 and q3_gndvi > 0.6:
        return 'Sugarcane (サトウキビ)'
    if 0.3 < q3_ndvi < 0.65 and abs(q3_ndvi - q1_ndvi) < 0.15:
        return 'Pineapple (パイナップル)'
    if q3_ndvi > 0.7 and abs(q3_ndvi - q1_ndvi) < 0.1:
        return 'Pasture (牧草地)'
    return 'Other/Unknown'

def run_pipeline():
    DATA_DIR = "/mnt/c/Users/iwaot/Documents/pesticide/kakenhi_2025_Kodama_sensei/model/swat_plus/data/landuse"
    FUDE_SHP = os.path.join(DATA_DIR, "ishigaki_fude_2025.shp")
    
    # Ishigaki BBox [min_lon, min_lat, max_lon, max_lat]
    bbox = [124.05, 24.25, 124.35, 24.60]
    
    q1_tif = os.path.join(DATA_DIR, "s2_cli_q1.tif")
    q3_tif = os.path.join(DATA_DIR, "s2_cli_q3.tif")
    
    # 1. Fetch Data
    if not os.path.exists(q1_tif):
        fetch_sentinel_indices(bbox, "2024-01-01/2024-03-31", q1_tif)
    if not os.path.exists(q3_tif):
        fetch_sentinel_indices(bbox, "2024-07-01/2024-09-30", q3_tif)
        
    # 2. Zonal Stats and Classify
    print("Loading polygons...")
    gdf = gpd.read_file(FUDE_SHP)
    
    print("Extracting statistics...")
    # Note: Band indexing starts from 1 in rasterio/rasterstats
    gdf['q1_ndvi'] = [x['mean'] for x in zonal_stats(gdf, q1_tif, band=1, stats=['mean'])]
    gdf['q1_bsi'] = [x['mean'] for x in zonal_stats(gdf, q1_tif, band=3, stats=['mean'])]
    gdf['q3_ndvi'] = [x['mean'] for x in zonal_stats(gdf, q3_tif, band=1, stats=['mean'])]
    gdf['q3_gndvi'] = [x['mean'] for x in zonal_stats(gdf, q3_tif, band=2, stats=['mean'])]
    
    print("Classifying...")
    gdf['crop_type'] = gdf.apply(classify_row, axis=1)
    
    output_shp = os.path.join(DATA_DIR, "ishigaki_crops_cli_final.shp")
    gdf.to_file(output_shp)
    print(f"Process complete. Result saved to: {output_shp}")

if __name__ == "__main__":
    run_pipeline()
