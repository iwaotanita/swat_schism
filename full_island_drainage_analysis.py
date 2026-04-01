import os
import numpy as np
from pysheds.grid import Grid
import geopandas as gpd
from shapely.geometry import shape, MultiPolygon
import rasterio
from rasterio.features import rasterize, shapes as rio_shapes

def analyze_full_drainage():
    dem_path = '/mnt/c/Users/iwaot/Documents/pesticide/kakenhi_2025_Kodama_sensei/model/swat_plus/data/dem/ishigaki_5m_utm51n.tif'
    landuse_path = '/mnt/c/Users/iwaot/Documents/pesticide/kakenhi_2025_Kodama_sensei/model/swat_plus/data/physical_base/landuse/④土地利用現況図/GISデータ（土地利用現況図）/H28年3月_石垣・与那国地域.shp'
    out_dir = '/mnt/c/Users/iwaot/Documents/pesticide/kakenhi_2025_Kodama_sensei/model/swat_plus/data/watersheds'
    os.makedirs(out_dir, exist_ok=True)

    print("Loading DEM and Land Use...")
    grid = Grid.from_raster(dem_path)
    dem = grid.read_raster(dem_path)
    
    print("Simulating artificial drainage (Road burning)...")
    lu = gpd.read_file(landuse_path).to_crs(epsg=32651)
    roads = lu[lu['TIMOKU'] == '道路']
    road_mask = rasterize([(geom, 1) for geom in roads.geometry], out_shape=dem.shape, transform=grid.affine, fill=0, dtype='uint8')
    dem[road_mask == 1] -= 0.5

    print("Conditioning DEM...")
    pit_filled = grid.fill_pits(dem)
    flooded = grid.fill_depressions(pit_filled)
    inflated = grid.resolve_flats(flooded)

    print("Flow Analysis...")
    fdir = grid.flowdir(inflated)
    acc = grid.accumulation(fdir)

    print("Outlet Detection...")
    # Top points of high accumulation
    flat_idx = np.argsort(acc.ravel())[-200:]
    y_out, x_out = np.unravel_index(flat_idx, acc.shape)

    print("Delineating Catchments (Iterative)...")
    catchments_id_grid = np.zeros(grid.shape, dtype=np.int32)
    for i, (y, x) in enumerate(zip(y_out, x_out)):
        try:
            catch = grid.catchment(x=x, y=y, fdir=fdir, xytype='index')
            catchments_id_grid[catch > 0] = i + 1
        except:
            continue
    
    print("Polygonizing catchments using rasterio...")
    results = []
    # Convert ID grid to shapes
    mask = (catchments_id_grid > 0)
    for s, v in rio_shapes(catchments_id_grid, mask=mask, transform=grid.affine):
        results.append({'id': int(v), 'geometry': shape(s)})
    
    if results:
        gdf_catchments = gpd.GeoDataFrame(results, crs='EPSG:32651')
        gdf_catchments.to_file(os.path.join(out_dir, 'all_catchments_full_coverage.geojson'), driver='GeoJSON')
        
        print("Identifying direct coastal runoff zones...")
        # Fix invalid geometries before union
        lu['geometry'] = lu.geometry.make_valid()
        land_mass = lu.geometry.union_all()
        
        gdf_catchments['geometry'] = gdf_catchments.geometry.make_valid()
        all_catch_union = gdf_catchments.geometry.union_all()
        direct_runoff_zones = land_mass.difference(all_catch_union)
        
        gdf_direct = gpd.GeoDataFrame([{'id': 0, 'type': 'Direct Runoff', 'geometry': direct_runoff_zones}], crs='EPSG:32651')
        gdf_direct.to_file(os.path.join(out_dir, 'direct_runoff_zones.geojson'), driver='GeoJSON')

    print(f"Success! Analysis complete. Total sub-basins: {len(results)}")

if __name__ == '__main__':
    analyze_full_drainage()
