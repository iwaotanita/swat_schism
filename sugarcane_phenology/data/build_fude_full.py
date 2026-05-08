#!/usr/bin/env python3
"""
build_fude_full.py — Select every upland fude polygon on Ishigaki for
the production-scale phenology run.

The strat750 PoC restricted to fude with H28 majority = サトウキビ畑 +
H28 cane cover ≥70%, i.e. parcels we already believe were cane in 2016.
For the production run we want every upland field (land_type=200), not
just known-cane ones, because:

  - Fields rotate cane ↔ pineapple ↔ vegetables over 19 years.
  - The classifier itself decides cane vs non-cane per cycle.
  - Pesticide modelling needs the per-(parcel, year) crop_state on
    every parcel, not only those that were cane at one snapshot in 2016.

Inputs:
  swat_plus/data/landuse/ishigaki_fude_2025.shp   14,789 fude polygons

Output (gitignored — regenerate from this script):
  data/fude_full_upland.shp                       all land_type=200
  data/fude_full_upland_with_h28.shp              same + H28 majority label
                                                  (joined for downstream
                                                  ground-truth checks)

Run from repo root:
    python sugarcane_phenology/data/build_fude_full.py
"""
from __future__ import annotations

import argparse
from pathlib import Path

import geopandas as gpd

FUDE_SRC = "swat_plus/data/landuse/ishigaki_fude_2025.shp"
FUDE_WITH_H28_SRC = "sugarcane_phenology/data/fude_with_h28.shp"
OUT_DIR = Path("sugarcane_phenology/data")

UPLAND_LAND_TYPE = 200   # 200 = 畑 (upland), 100 = 田 (paddy)
MIN_AREA_M2 = 1000       # drop micro-slivers


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--min-area-m2", type=float, default=MIN_AREA_M2)
    args = ap.parse_args()

    print(f"Reading {FUDE_SRC}")
    fude = gpd.read_file(FUDE_SRC)
    print(f"  n={len(fude)}, land_type counts: "
          f"{fude.land_type.value_counts().to_dict()}")

    upland = fude[fude.land_type == UPLAND_LAND_TYPE].reset_index(drop=True)
    print(f"  upland (land_type={UPLAND_LAND_TYPE}): {len(upland)}")

    upland_utm = upland.to_crs(32651)
    upland_utm["area_m2"] = upland_utm.geometry.area
    keep = upland_utm.area_m2 >= args.min_area_m2
    upland_utm = upland_utm[keep].reset_index(drop=True)
    print(f"  ≥{args.min_area_m2:.0f} m² area: {len(upland_utm)}")

    # Plain upland output
    out_path = OUT_DIR / "fude_full_upland.shp"
    upland_utm.drop(columns=["area_m2"]).to_crs(4326).to_file(out_path)
    print(f"  → {out_path}  (n={len(upland_utm)})")

    # Joined-with-H28 output (so downstream can use H28 majority for
    # ground-truth comparison without re-running build_fude_with_h28.py)
    if Path(FUDE_WITH_H28_SRC).exists():
        h28 = gpd.read_file(FUDE_WITH_H28_SRC)[["polygon_uu", "h28_majori",
                                                  "h28_cover_", "h28_cane_c"]]
        merged = upland_utm.merge(h28, on="polygon_uu", how="left")
        out_with_h28 = OUT_DIR / "fude_full_upland_with_h28.shp"
        merged.drop(columns=["area_m2"]).to_crs(4326).to_file(out_with_h28)
        print(f"  → {out_with_h28}  (n={len(merged)})")
        print(f"  H28 majority class distribution among upland fude:")
        print(merged["h28_majori"].value_counts().head(10))
    else:
        print(f"  (skipping H28 join — {FUDE_WITH_H28_SRC} not found; "
              f"run build_fude_with_h28.py first)")


if __name__ == "__main__":
    main()
