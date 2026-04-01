import os
import glob
import numpy as np
import rasterio
from rasterio.transform import from_origin
import xml.etree.ElementTree as ET

def parse_xml_dem_robust(xml_path):
    tree = ET.parse(xml_path)
    root = tree.getroot()
    ns = {'gml': 'http://www.opengis.net/gml/3.2'}
    
    # 1. Bounds
    lower = root.find('.//gml:lowerCorner', ns).text.split()
    upper = root.find('.//gml:upperCorner', ns).text.split()
    lat_min, lon_min = float(lower[0]), float(lower[1])
    lat_max, lon_max = float(upper[0]), float(upper[1])
    
    # 2. Grid Size
    grid_env = root.find('.//gml:high', ns).text.split()
    cols = int(grid_env[0]) + 1
    rows = int(grid_env[1]) + 1
    
    # 3. Elevation Values
    # JPGIS tupleList format: each line is "タイプ,標高値"
    # e.g. "地表面,0.12" or "データなし,-9999.00"
    # Values are listed sequentially in row-major order from the northwest corner.
    tuple_list = root.find('.//gml:tupleList', ns).text.strip().split('\n')

    data = np.full((rows, cols), np.nan, dtype=np.float32)

    for i, line in enumerate(tuple_list):
        if i >= rows * cols:
            break
        parts = line.strip().split(',')
        if len(parts) >= 2:
            try:
                val = float(parts[1])
                if val > -9000:
                    data[i // cols, i % cols] = val
            except:
                continue
    
    res_x = (lon_max - lon_min) / cols
    res_y = (lat_max - lat_min) / rows
    transform = from_origin(lon_min, lat_max, res_x, res_y)
    
    return data, transform

def run_conversion_v2(input_dir, output_dir):
    os.makedirs(output_dir, exist_ok=True)
    xml_files = [f for f in glob.glob(os.path.join(input_dir, "*.xml")) if "fmdid" not in f]
    
    for xml_path in xml_files:
        try:
            base_name = os.path.basename(xml_path).replace(".xml", ".tif")
            out_path = os.path.join(output_dir, base_name)
            
            data, transform = parse_xml_dem_robust(xml_path)
            
            with rasterio.open(
                out_path, 'w', driver='GTiff',
                height=data.shape[0], width=data.shape[1],
                count=1, dtype='float32',
                crs='EPSG:4326',
                transform=transform,
                nodata=np.nan
            ) as dst:
                dst.write(data, 1)
        except Exception as e:
            print(f"Skipping {xml_path}: {e}")

if __name__ == "__main__":
    RAW_DIR = "/mnt/c/Users/iwaot/Documents/pesticide/kakenhi_2025_Kodama_sensei/model/swat_plus/data/dem/new_5m_raw"
    TIF_DIR = "/mnt/c/Users/iwaot/Documents/pesticide/kakenhi_2025_Kodama_sensei/model/swat_plus/data/dem/new_5m_tif_v2"
    run_conversion_v2(RAW_DIR, TIF_DIR)
    print("Robust conversion complete.")
