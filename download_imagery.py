import os
import sys
import getpass
import geopandas as gpd
import numpy as np
import rasterio
from rasterio.transform import from_bounds
from sentinelhub import (
    SHConfig, 
    SentinelHubRequest, 
    DataCollection, 
    BBox, 
    CRS, 
    MimeType,
    bbox_to_dimensions
)

def download_step():
    print("\n--- STEP 1: DOWNLOAD SATELLITE IMAGERY ---")
    
    # 1. Credentials
    print("Please enter your Sentinel Hub Client ID: ", end="", flush=True)
    client_id = sys.stdin.readline().strip()
    client_secret = getpass.getpass("Please enter your Sentinel Hub Client Secret (hidden): ")

    config = SHConfig()
    config.sh_client_id = client_id
    config.sh_client_secret = client_secret

    # 2. Get Bounds from Shapefile
    print("Reading Ishigaki plot boundaries...")
    try:
        gdf = gpd.read_file('model/swat_plus/data/landuse/ishigaki_fude_2025.shp')
        gdf_4326 = gdf.to_crs(epsg=4326)
        bbox = BBox(gdf_4326.total_bounds, crs=CRS.WGS84)
        width, height = bbox_to_dimensions(bbox, resolution=10)
        print(f"Targeting 10m resolution: {width}x{height} pixels.")
    except Exception as e:
        print(f"Error reading shapefile: {e}")
        return

    # 3. Request Definition
    evalscript = """
    //VERSION=3
    function setup() {
      return {
        input: ["B04", "B08", "SCL"],
        output: { bands: 1, sampleType: "FLOAT32" }
      };
    }
    function evaluatePixel(sample) {
      if ([3, 8, 9].includes(sample.SCL)) return [NaN];
      let ndvi = (sample.B08 - sample.B04) / (sample.B08 + sample.B04);
      return [ndvi];
    }
    """

    print("Connecting to Sentinel Hub and downloading July 2024 NDVI...")
    try:
        request = SentinelHubRequest(
            evalscript=evalscript,
            input_data=[
                SentinelHubRequest.input_data(
                    data_collection=DataCollection.SENTINEL2_L2A,
                    time_interval=('2024-07-01', '2024-07-31')
                )
            ],
            responses=[SentinelHubRequest.output_response("default", MimeType.TIFF)],
            bbox=bbox,
            size=(width, height),
            config=config
        )
        
        data = request.get_data()[0]
        
        # 4. Save to GeoTIFF
        output_file = "ishigaki_ndvi_2024_july.tif"
        transform = from_bounds(*gdf_4326.total_bounds, width, height)
        
        with rasterio.open(
            output_file, 'w',
            driver='GTiff',
            height=height,
            width=width,
            count=1,
            dtype='float32',
            crs='EPSG:4326',
            transform=transform,
            nodata=np.nan
        ) as dst:
            dst.write(data, 1)
            
        print(f"\nSUCCESS! Imagery downloaded and saved as: {output_file}")
        print("You can now proceed to Step 2: Analysis.")

    except Exception as e:
        print(f"\nDOWNLOAD FAILED: {e}")

if __name__ == "__main__":
    download_step()
