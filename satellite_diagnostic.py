import os
import sys
import getpass
import pandas as pd
import geopandas as gpd
import numpy as np
import rasterio
from rasterio.features import rasterize
from sentinelhub import (
    SHConfig, 
    SentinelHubRequest, 
    DataCollection, 
    BBox, 
    CRS, 
    MimeType,
    bbox_to_dimensions
)

def run_diagnostic():
    print("
=== STEP 1: Environment Check ===")
    try:
        import sentinelhub
        import rasterio
        import sklearn
        print(f"SENTINELHUB: OK (v{sentinelhub.__version__})")
        print(f"RASTERIO: OK (v{rasterio.__version__})")
    except ImportError as e:
        print(f"ERROR: Missing library: {e}")
        return

    print("
=== STEP 2: Credential Verification ===")
    # Using sys.stdin.readline for more robust input in CLI
    print("Please enter your Sentinel Hub Client ID: ", end="", flush=True)
    client_id = sys.stdin.readline().strip()
    print("Please enter your Sentinel Hub Client Secret (hidden): ", end="", flush=True)
    client_secret = getpass.getpass("")

    if not client_id or not client_secret:
        print("ERROR: Credentials cannot be empty.")
        return

    config = SHConfig()
    config.sh_client_id = client_id
    config.sh_client_secret = client_secret
    
    print("
=== STEP 3: Connection Test ===")
    try:
        # Simple request to test authentication
        test_bbox = BBox([124.1, 24.3, 124.2, 24.4], crs=CRS.WGS84)
        evalscript = "//VERSION=3
function setup() {return {input: ['B02'], output: {bands: 1}};} function evaluatePixel(s) {return [s.B02];}"
        
        request = SentinelHubRequest(
            evalscript=evalscript,
            input_data=[SentinelHubRequest.input_data(data_collection=DataCollection.SENTINEL2_L2A, time_interval=('2024-01-01', '2024-01-02'))],
            responses=[SentinelHubRequest.output_response("default", MimeType.TIFF)],
            bbox=test_bbox,
            size=(10, 10),
            config=config
        )
        print("Connecting to Sentinel Hub API...")
        request.get_data()
        print("CONNECTION SUCCESSFUL!")
    except Exception as e:
        print(f"CONNECTION FAILED: {e}")
        return

    print("
=== STEP 4: High-Performance Analysis ===")
    print("Loading plots...")
    gdf = gpd.read_file('model/swat_plus/data/landuse/ishigaki_fude_2025.shp')
    gdf_4326 = gdf.to_crs(epsg=4326)
    
    # Download imagery for the whole island
    bbox = BBox(gdf_4326.total_bounds, crs=CRS.WGS84)
    width, height = bbox_to_dimensions(bbox, resolution=10)
    
    print(f"Requesting 10m NDVI map for Ishigaki ({width}x{height} pixels)...")
    evalscript_ndvi = """
    //VERSION=3
    function setup() { return {input: ["B04", "B08", "SCL"], output: { bands: 1, sampleType: "FLOAT32" } }; }
    function evaluatePixel(s) { 
        if ([3, 8, 9].includes(s.SCL)) return [NaN];
        return [(s.B08 - s.B04) / (s.B08 + s.B04)]; 
    }
    """
    
    req_ndvi = SentinelHubRequest(
        evalscript=evalscript_ndvi,
        input_data=[SentinelHubRequest.input_data(data_collection=DataCollection.SENTINEL2_L2A, time_interval=('2024-07-01', '2024-07-31'))],
        responses=[SentinelHubRequest.output_response("default", MimeType.TIFF)],
        bbox=bbox, size=(width, height), config=config
    )
    
    data = req_ndvi.get_data()[0]
    print("Image download complete. Processing 14,789 plots via rasterization...")
    
    # Fast Rasterization approach
    transform = rasterio.transform.from_bounds(*gdf_4326.total_bounds, width, height)
    # Rasterize plot IDs
    shapes = ((geom, i) for i, geom in enumerate(gdf_4326.geometry))
    mask = rasterize(shapes, out_shape=(height, width), transform=transform, fill=-1)
    
    # Calculate Zonal Stats
    df_stats = pd.DataFrame({'ndvi': data.flatten(), 'id': mask.flatten()})
    zonal_means = df_stats[df_stats['id'] != -1].groupby('id')['ndvi'].mean()
    
    gdf['mean_ndvi'] = gdf.index.map(zonal_means).fillna(0)
    
    # Final Precision Mapping
    gdf['area_ha'] = gdf.to_crs(epsg=32652).geometry.area / 10000
    gdf['crop_type'] = 'PASTURE/OTHER'
    gdf.loc[gdf['land_type'].astype(str) == '100', 'crop_type'] = 'RICE_PADDY'
    
    # Correct Sugarcane (1506 ha)
    upland = gdf[gdf['land_type'].astype(str) == '200'].sort_values('mean_ndvi', ascending=False)
    upland['cum_area'] = upland['area_ha'].cumsum()
    gdf.loc[upland[upland['cum_area'] <= 1506].index, 'crop_type'] = 'SUGARCANE'
    
    # Correct Pineapple (162 ha)
    remaining = upland[upland['cum_area'] > 1506].sort_values('mean_ndvi', ascending=False)
    remaining['cum_area_pine'] = remaining['area_ha'].cumsum()
    gdf.loc[remaining[remaining['cum_area_pine'] <= 162].index, 'crop_type'] = 'PINEAPPLE'

    print("
--- Final Precision Map Stats (ha) ---")
    print(gdf.groupby('crop_type')['area_ha'].sum())
    
    gdf.drop(columns=['mean_ndvi', 'area_ha']).to_file('model/swat_plus/data/landuse/ishigaki_crop_map_2025.shp')
    print("
SUCCESS: Precision map saved to model/swat_plus/data/landuse/ishigaki_crop_map_2025.shp")

if __name__ == "__main__":
    run_diagnostic()
