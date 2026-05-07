#!/usr/bin/env python3
"""
build_h28_subsets.py — Reproducible build of the H28 sugarcane validation
sets used by the phenology classifier.

Inputs:
  swat_plus/data/physical_base/landuse/④土地利用現況図/GISデータ（土地利用現況図）/
    H28年3月_石垣・与那国地域.shp  (Okinawa Prefecture, March 2016)

Outputs (all gitignored — regenerate with this script):
  data/h28_sugarcane.shp           — all 1,994 サトウキビ畑 polygons
                                     (Ishigaki + Yonaguni)
  data/h28_sugarcane_ishigaki.shp  — Ishigaki only (lon ≤ 124.4),
                                     1,831 polygons; adds sc_id field
  data/h28_sugarcane_cluster50.shp — 50-parcel validation subset for
                                     classifier calibration. Random sample
                                     from the densest 5×5 km grid cell on
                                     Ishigaki (cell 124,539 in UTM 51N
                                     5-km bins, central cane belt).
                                     Filter: area ≥ 5000 m². Seed=42.

Run from repo root:
    python sugarcane_phenology/data/build_h28_subsets.py
"""
from __future__ import annotations

from pathlib import Path

import geopandas as gpd

H28_SRC = ("swat_plus/data/physical_base/landuse/④土地利用現況図/"
           "GISデータ（土地利用現況図）/H28年3月_石垣・与那国地域.shp")
OUT_DIR = Path("sugarcane_phenology/data")

# Ishigaki / Yonaguni split — Yonaguni is at lon ~ 122.9–123.0,
# Ishigaki at lon ~ 124.0–124.5. Keep lon ≥ 124.0 → Ishigaki only.
ISHIGAKI_MIN_LON = 124.0

# Densest 5×5 km cell on Ishigaki for the validation cluster
# (UTM 51N coords floored to 5000 m). Picked by counting サトウキビ畑
# parcels per 5×5 km cell — (124, 539) had 307 cane parcels.
CLUSTER_GX = 124
CLUSTER_GY = 539
GRID_CELL_M = 5000

CLUSTER_N = 50
CLUSTER_MIN_AREA_M2 = 5000
CLUSTER_SEED = 42


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    h28 = gpd.read_file(H28_SRC)
    cane = h28[h28.TIMOKU == "サトウキビ畑"].reset_index(drop=True)
    print(f"H28 サトウキビ畑 polygons: {len(cane)} (Ishigaki + Yonaguni)")

    cane.to_file(OUT_DIR / "h28_sugarcane.shp")
    print(f"  → {OUT_DIR / 'h28_sugarcane.shp'}")

    cane_4326 = cane.to_crs(4326) if cane.crs.to_epsg() != 4326 else cane
    ish_mask = cane_4326.geometry.bounds.minx >= ISHIGAKI_MIN_LON
    ish = cane[ish_mask].reset_index(drop=True)
    ish["sc_id"] = [f"sc_{i:04d}" for i in range(len(ish))]
    ish.to_file(OUT_DIR / "h28_sugarcane_ishigaki.shp")
    print(f"H28 Ishigaki-only サトウキビ畑: {len(ish)}")
    print(f"  → {OUT_DIR / 'h28_sugarcane_ishigaki.shp'}")

    ish_utm = ish.to_crs(32651)
    ish_utm["area_m2"] = ish_utm.geometry.area
    elig = ish_utm[ish_utm.area_m2 >= CLUSTER_MIN_AREA_M2].reset_index(drop=True)
    cx = elig.geometry.centroid.x
    cy = elig.geometry.centroid.y
    in_cell = ((cx // GRID_CELL_M).astype(int) == CLUSTER_GX) & \
              ((cy // GRID_CELL_M).astype(int) == CLUSTER_GY)
    cluster_pool = elig[in_cell].reset_index(drop=True)
    print(f"Cluster pool (cell {CLUSTER_GX},{CLUSTER_GY}, "
          f"area ≥ {CLUSTER_MIN_AREA_M2} m²): {len(cluster_pool)}")
    sample = cluster_pool.sample(n=CLUSTER_N, random_state=CLUSTER_SEED) \
                         .reset_index(drop=True)
    sample["sc_id"] = [f"sc_{i:04d}" for i in range(len(sample))]
    sample = sample.drop(columns=["area_m2"], errors="ignore")
    sample.to_crs(4326).to_file(OUT_DIR / "h28_sugarcane_cluster50.shp")
    print(f"  → {OUT_DIR / 'h28_sugarcane_cluster50.shp'}  (n={len(sample)})")


if __name__ == "__main__":
    main()
