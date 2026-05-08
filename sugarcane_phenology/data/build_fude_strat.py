#!/usr/bin/env python3
"""
build_fude_strat.py — Island-wide stratified subsample of cane-majority
fude polygons for the Fude PoC pass.

Stratify by 5×5 km UTM-51N grid cells so the sample covers the whole
island, not just the central cane belt. Quota per cell with a randomly
drawn fallback handles dense (200+ parcel) and sparse (1–5 parcel) cells
the same way.

Inputs:
  data/fude_with_h28_sugarcane.shp  (built by build_fude_with_h28.py)

Output (gitignored — regenerate from this script):
  data/fude_h28_cane_strat750.shp   default ~750 parcels island-wide

Filters:
  area ≥ 5000 m²
  h28_cane_cover_pct ≥ 70%

Run from repo root:
    python sugarcane_phenology/data/build_fude_strat.py
"""
from __future__ import annotations

import argparse
from pathlib import Path

import geopandas as gpd
import numpy as np

CANE_SRC = "sugarcane_phenology/data/fude_with_h28_sugarcane.shp"
OUT_DIR = Path("sugarcane_phenology/data")

GRID_CELL_M = 5000
DEFAULT_TARGET_N = 750
DEFAULT_PER_CELL_CAP = 25     # at most this many parcels per cell
DEFAULT_MIN_AREA_M2 = 5000
DEFAULT_MIN_CANE_COVER = 70.0  # %
SEED = 42


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--target-n", type=int, default=DEFAULT_TARGET_N)
    ap.add_argument("--per-cell-cap", type=int, default=DEFAULT_PER_CELL_CAP)
    ap.add_argument("--min-area-m2", type=float, default=DEFAULT_MIN_AREA_M2)
    ap.add_argument("--min-cane-cover", type=float, default=DEFAULT_MIN_CANE_COVER)
    ap.add_argument("--out", default=str(OUT_DIR / "fude_h28_cane_strat750.shp"))
    args = ap.parse_args()

    print(f"Reading {CANE_SRC}")
    cane = gpd.read_file(CANE_SRC).to_crs(32651)
    cane["area_m2"] = cane.geometry.area
    print(f"  n={len(cane)} cane-majority fude polygons")

    elig = cane[(cane.area_m2 >= args.min_area_m2) &
                (cane.h28_cane_c >= args.min_cane_cover)].reset_index(drop=True)
    print(f"  eligible (area ≥ {args.min_area_m2:.0f} m², "
          f"cane cover ≥ {args.min_cane_cover}%): {len(elig)}")

    cx = elig.geometry.centroid.x.to_numpy()
    cy = elig.geometry.centroid.y.to_numpy()
    elig["_gx"] = (cx // GRID_CELL_M).astype(int)
    elig["_gy"] = (cy // GRID_CELL_M).astype(int)
    cells = elig.groupby(["_gx", "_gy"])
    print(f"  occupied 5×5 km cells: {cells.ngroups}")

    rng = np.random.default_rng(SEED)
    picks = []
    # Pass 1: per-cell cap
    per_cell = max(1, args.target_n // cells.ngroups)
    per_cell = min(per_cell, args.per_cell_cap)
    print(f"  pass 1: up to {per_cell} per cell across {cells.ngroups} cells")
    for _, group in cells:
        n = min(per_cell, len(group))
        sel = group.sample(n=n, random_state=int(rng.integers(2**31)))
        picks.append(sel)
    sample = gpd.GeoDataFrame(
        gpd.pd.concat(picks, ignore_index=True), crs=elig.crs)
    print(f"  pass 1 yield: {len(sample)}")

    # Pass 2: top-up from leftovers if under target
    if len(sample) < args.target_n:
        deficit = args.target_n - len(sample)
        leftover = elig[~elig.polygon_uu.isin(sample.polygon_uu)]
        n2 = min(deficit, len(leftover))
        if n2 > 0:
            extra = leftover.sample(n=n2, random_state=int(rng.integers(2**31)))
            sample = gpd.GeoDataFrame(
                gpd.pd.concat([sample, extra], ignore_index=True),
                crs=elig.crs)
            print(f"  pass 2 top-up: +{n2} → {len(sample)}")

    sample = sample.drop(columns=["_gx", "_gy", "area_m2"], errors="ignore")
    sample["sc_id"] = [f"st_{i:04d}" for i in range(len(sample))]
    out_path = Path(args.out)
    sample.to_crs(4326).to_file(out_path)
    print(f"\n  → {out_path}  (n={len(sample)})")
    print(f"  cells covered: "
          f"{sample.geometry.centroid.x.div(GRID_CELL_M).astype(int).nunique() * 1}× "
          f"various; check map for spatial distribution")


if __name__ == "__main__":
    main()
