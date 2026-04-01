import os
import numpy as np
from pysheds.grid import Grid
import geopandas as gpd
from shapely.geometry import shape

def delineate():
    dem_path = '/mnt/c/Users/iwaot/Documents/pesticide/kakenhi_2025_Kodama_sensei/model/swat_plus/data/dem/ishigaki_5m_utm51n.tif'
    out_dir = '/mnt/c/Users/iwaot/Documents/pesticide/kakenhi_2025_Kodama_sensei/model/swat_plus/data/watersheds'
    os.makedirs(out_dir, exist_ok=True)

    print("Loading DEM...")
    grid = Grid.from_raster(dem_path)
    dem = grid.read_raster(dem_path)

    print("Filling pits...")
    pit_filled_dem = grid.fill_pits(dem)
    
    print("Filling depressions...")
    flooded_dem = grid.fill_depressions(pit_filled_dem)
    
    print("Resolving flats...")
    inflated_dem = grid.resolve_flats(flooded_dem)

    print("Calculating flow direction...")
    # D8 flow direction
    fdir = grid.flowdir(inflated_dem)
    
    print("Calculating flow accumulation...")
    acc = grid.accumulation(fdir)

    # Define some approximate outlet locations in UTM 51N (converted from Lat/Lon)
    # These are search windows to find the point of max accumulation (the river mouth)
    # Miyara: approx 419500, 2693500
    # Todoroki: approx 425000, 2696000
    # Nagura: approx 413000, 2698500
    
    outlets = {
        'Miyara': (621500, 2693500),
        'Todoroki': (627500, 2697000),
        'Nagura': (615000, 2699500)
    }

    catchments = []
    
    for name, (x, y) in outlets.items():
        print(f"Delineating {name}...")
        # Snap to highest accumulation within 500m
        try:
            x_snap, y_snap = grid.snap_to_mask(acc > 1000, (x, y), return_dist=False)
            catch = grid.catchment(x=x_snap, y=y_snap, fdir=fdir, xytype='coordinate')
            
            # Extract polygon
            catch_view = grid.view(catch, nodata=0)
            shapes = grid.polygonize(catch_view)
            
            for poly, val in shapes:
                if val != 0:
                    geom = shape(poly)
                    catchments.append({'name': name, 'geometry': geom})
        except Exception as e:
            print(f"Failed to delineate {name}: {e}")

    if catchments:
        gdf = gpd.GeoDataFrame(catchments, crs='EPSG:32651')
        out_path = os.path.join(out_dir, 'major_watersheds.geojson')
        gdf.to_file(out_path, driver='GeoJSON')
        print(f"Watersheds saved to {out_path}")
        
        # Also extract stream network for visualization/check
        print("Extracting stream network...")
        streams = grid.extract_river(fdir, acc > 5000) # Threshold for streams
        stream_path = os.path.join(out_dir, 'stream_network.geojson')
        
        # Convert streams to GeoDataFrame
        stream_features = []
        for line, val in grid.polygonize(streams): # This is a placeholder logic for streams
             pass
        # Pysheds extract_river returns a view, converting to features is complex, skipping for now
        # but let's at least save the catchments.

if __name__ == '__main__':
    delineate()
