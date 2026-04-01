import os
import geopandas as gpd
import rasterio
from rasterstats import zonal_stats
import pandas as pd
import numpy as np

"""
Ishigaki Island Crop Classifier (Rule-based / Transferable Logic)
---------------------------------------------------------------
This script classifies crops using quarterly Sentinel-2 composites.
The logic is based on:
1. Ishihara et al. (2014) - Phenological signatures of Sugarcane vs Pineapple.
2. Che et al. (2024) - Thresholds for tropical crop mapping (Zhanjiang dataset).

Required Rasters (10m resolution):
- s2_q1_indices.tif (Jan-Mar: Sugarcane Harvest period)
- s2_q3_indices.tif (Jul-Sep: Growth period)
- (Bands: 0: NDVI, 1: GNDVI, 2: BSI, 3: LSWI)
"""

def classify_row(row):
    """
    Rule-based classification logic
    """
    # Thresholds based on Che et al. (2024) and Ishihara et al. (2014)
    # Sugarcane: High GNDVI in Q3, sharp BSI spike in Q1 (if harvested)
    # Pineapple: Stable, moderate NDVI (lower than Q3 Sugarcane)
    # Paddy: Very high LSWI in Q2 (puddling/transplanting)
    
    q1_ndvi = row.get('q1_ndvi_mean', 0)
    q3_ndvi = row.get('q3_ndvi_mean', 0)
    q1_bsi = row.get('q1_bsi_mean', 0)
    q3_gndvi = row.get('q3_gndvi_mean', 0)
    
    # 1. Sugarcane (Harvest/Growth cycle)
    # Characteristic: Sharp drop in NDVI or high BSI in Q1 due to harvesting
    if q1_bsi > 0.15 and q3_gndvi > 0.6:
        return 'Sugarcane (サトウキビ)'
    
    # 2. Pineapple (Stable perennial)
    # Characteristic: NDVI stays between 0.3 and 0.6 mostly, less change than sugarcane
    if 0.3 < q3_ndvi < 0.65 and abs(q3_ndvi - q1_ndvi) < 0.15:
        return 'Pineapple (パイナップル)'
    
    # 3. Pasture / Grass (Stable high NDVI)
    if q3_ndvi > 0.7 and abs(q3_ndvi - q1_ndvi) < 0.1:
        return 'Pasture (牧草地)'
    
    return 'Other/Unknown'

def process_classification(fude_path, raster_q1, raster_q3, output_path):
    print(f"Loading field polygons from {fude_path}...")
    gdf = gpd.read_file(fude_path)
    
    # Define stats to calculate
    # Assumes raster bands: 0:NDVI, 1:GNDVI, 2:BSI
    stats_list = ['mean']
    
    print("Extracting Q1 statistics (Harvest period)...")
    q1_stats = zonal_stats(gdf, raster_q1, band=1, stats=stats_list) # NDVI
    gdf['q1_ndvi_mean'] = [x['mean'] for x in q1_stats]
    
    q1_bsi_stats = zonal_stats(gdf, raster_q1, band=3, stats=stats_list) # BSI (band 3)
    gdf['q1_bsi_mean'] = [x['mean'] for x in q1_bsi_stats]

    print("Extracting Q3 statistics (Growth period)...")
    q3_stats = zonal_stats(gdf, raster_q3, band=1, stats=stats_list) # NDVI
    gdf['q3_ndvi_mean'] = [x['mean'] for x in q3_stats]
    
    q3_gndvi_stats = zonal_stats(gdf, raster_q3, band=2, stats=stats_list) # GNDVI (band 2)
    gdf['q3_gndvi_mean'] = [x['mean'] for x in q3_gndvi_stats]

    print("Applying classification rules...")
    gdf['crop_type'] = gdf.apply(classify_row, axis=1)
    
    print(f"Saving results to {output_path}...")
    gdf.to_file(output_path)
    print("Done.")

if __name__ == "__main__":
    # Paths (Adjust according to actual data availability)
    DATA_DIR = "/mnt/c/Users/iwaot/Documents/pesticide/kakenhi_2025_Kodama_sensei/model/swat_plus/data/landuse"
    FUDE_SHP = os.path.join(DATA_DIR, "ishigaki_fude_2025.shp")
    
    # These rasters need to be generated via GEE (Script provided below)
    RASTER_Q1 = os.path.join(DATA_DIR, "s2_ishigaki_2024q1_indices.tif")
    RASTER_Q3 = os.path.join(DATA_DIR, "s2_ishigaki_2024q3_indices.tif")
    
    OUTPUT_SHP = os.path.join(DATA_DIR, "ishigaki_classified_crops_v1.shp")
    
    if os.path.exists(RASTER_Q1) and os.path.exists(RASTER_Q3):
        process_classification(FUDE_SHP, RASTER_Q1, RASTER_Q3, OUTPUT_SHP)
    else:
        print("Error: Sentinel-2 rasters not found.")
        print("Please use the following GEE script to generate the required TIF files:")
        print("-" * 30)
        print("""
/**
 * GEE Script for Ishigaki Crop Mapping (Sentinel-2 Quarterly Indices)
 * Copy and paste this into Google Earth Engine Code Editor
 */

var area = ee.FeatureCollection("FAO/GAUL/2015/level2")
            .filter(ee.Filter.eq('ADM2_NAME', 'Ishigaki-shi'));

function maskS2clouds(image) {
  var qa = image.select('QA60');
  var cloudBitMask = 1 << 10;
  var cirrusBitMask = 1 << 11;
  var mask = qa.bitwiseAnd(cloudBitMask).eq(0)
      .and(qa.bitwiseAnd(cirrusBitMask).eq(0));
  return image.updateMask(mask).divide(10000);
}

function addIndices(image) {
  var ndvi = image.normalizedDifference(['B8', 'B4']).rename('NDVI');
  var gndvi = image.normalizedDifference(['B8', 'B3']).rename('GNDVI');
  var bsi = image.expression(
    '((B11 + B4) - (B8 + B2)) / ((B11 + B4) + (B8 + B2))', {
      'B11': image.select('B11'),
      'B8': image.select('B8'),
      'B4': image.select('B4'),
      'B2': image.select('B2')
    }).rename('BSI');
  return image.addBands([ndvi, gndvi, bsi]);
}

var s2 = ee.ImageCollection("COPERNICUS/S2_SR")
    .filterBounds(area)
    .map(maskS2clouds)
    .map(addIndices);

var q1_2024 = s2.filterDate('2024-01-01', '2024-03-31').median().clip(area);
var q3_2024 = s2.filterDate('2024-07-01', '2024-09-30').median().clip(area);

Export.image.toDrive({
  image: q1_2024.select(['NDVI', 'GNDVI', 'BSI']),
  description: 's2_ishigaki_2024q1_indices',
  scale: 10,
  region: area.geometry(),
  fileFormat: 'GeoTIFF'
});

Export.image.toDrive({
  image: q3_2024.select(['NDVI', 'GNDVI', 'BSI']),
  description: 's2_ishigaki_2024q3_indices',
  scale: 10,
  region: area.geometry(),
  fileFormat: 'GeoTIFF'
});
        """)
