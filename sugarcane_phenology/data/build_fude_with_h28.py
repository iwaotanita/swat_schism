#!/usr/bin/env python3
"""
build_fude_with_h28.py — Spatial-majority join of H28 (Okinawa Pref. 2016
土地利用現況図) crop labels onto MAFF 筆ポリゴン (fude polygons, 2025).

Each fude polygon is one farmer-managed field. H28 polygons are contiguous
land-use blocks that may merge several fude polygons. For each fude, we
find the H28 TIMOKU class with the largest area inside it and attach
that as the field's crop label.

Outputs (gitignored — regenerate from this script):
  data/fude_with_h28.shp                — all 14,789 fude polygons with
                                          h28_majority TIMOKU + h28_cover_pct
  data/fude_with_h28_sugarcane.shp      — fude polygons whose H28 majority
                                          class is サトウキビ畑 (cane fields)
  data/fude_h28_cane_cluster50.shp      — 50-fude validation subset for
                                          phenology calibration; restricted
                                          to the same dense central-Ishigaki
                                          5×5 km cell as the earlier H28
                                          cluster (cell 124,539, UTM 51N).
                                          Filters: H28 cane cover ≥ 70%,
                                          area ≥ 5000 m². Seed=42.

Run from repo root:
    python sugarcane_phenology/data/build_fude_with_h28.py
"""
from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

FUDE_SRC = "swat_plus/data/landuse/ishigaki_fude_2025.shp"
H28_SRC = ("swat_plus/data/physical_base/landuse/④土地利用現況図/"
           "GISデータ（土地利用現況図）/H28年3月_石垣・与那国地域.shp")
OUT_DIR = Path("sugarcane_phenology/data")

# Same cluster cell as build_h28_subsets.py — central-Ishigaki cane belt.
CLUSTER_GX = 124
CLUSTER_GY = 539
GRID_CELL_M = 5000

CLUSTER_N = 50
CLUSTER_MIN_AREA_M2 = 5000
CLUSTER_MIN_CANE_COVER = 0.70   # ≥70% of fude area is H28 cane
CLUSTER_SEED = 42


def majority_h28_per_fude(fude: gpd.GeoDataFrame,
                          h28: gpd.GeoDataFrame) -> pd.DataFrame:
    """Return one row per fude polygon with majority H28 TIMOKU label.

    Uses sjoin to find H28 candidates that intersect each fude, then
    intersects geometries to compute exact overlap area. O(n_fude · k)
    with k = mean H28 polygons per fude (typically 1–3).
    """
    h28 = h28.reset_index(drop=True).copy()
    h28["geometry"] = h28.geometry.make_valid()
    fude = fude.copy()
    fude["geometry"] = fude.geometry.make_valid()
    h28["h28_idx"] = np.arange(len(h28))
    sj = gpd.sjoin(fude[["polygon_uu", "geometry"]],
                   h28[["h28_idx", "TIMOKU", "geometry"]],
                   how="left", predicate="intersects")
    fude_geoms = fude.set_index("polygon_uu").geometry
    h28_geoms = h28.set_index("h28_idx").geometry
    rows = []
    for _, r in sj.iterrows():
        if pd.isna(r.h28_idx):
            rows.append({"polygon_uu": r.polygon_uu,
                         "TIMOKU": "NONE", "area": 0.0})
            continue
        fg = fude_geoms.loc[r.polygon_uu]
        hg = h28_geoms.loc[int(r.h28_idx)]
        try:
            inter_area = fg.intersection(hg).area
        except Exception:
            # Fall back to small-grid-snapped intersection on residual
            # topology errors from make_valid
            from shapely import set_precision
            inter_area = (set_precision(fg, 0.01)
                          .intersection(set_precision(hg, 0.01)).area)
        rows.append({"polygon_uu": r.polygon_uu,
                     "TIMOKU": r.TIMOKU,
                     "area": inter_area})
    pairs = pd.DataFrame(rows)
    fude_area = fude.set_index("polygon_uu").geometry.area
    grouped = (pairs.groupby(["polygon_uu", "TIMOKU"])["area"]
                    .sum().reset_index())
    idx = grouped.groupby("polygon_uu")["area"].idxmax()
    majority = grouped.loc[idx].rename(
        columns={"TIMOKU": "h28_majority", "area": "h28_majority_area"})
    cane_area = (pairs[pairs.TIMOKU == "サトウキビ畑"]
                 .groupby("polygon_uu")["area"].sum()
                 .rename("h28_cane_area"))
    out = (majority.set_index("polygon_uu")
                   .join(cane_area, how="left").fillna({"h28_cane_area": 0.0}))
    out["fude_area_m2"] = fude_area.reindex(out.index)
    out["h28_cover_pct"] = (out["h28_majority_area"]
                             / out["fude_area_m2"] * 100).round(1)
    out["h28_cane_cover_pct"] = (out["h28_cane_area"]
                                  / out["fude_area_m2"] * 100).round(1)
    return out.reset_index()


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Reading fude: {FUDE_SRC}")
    fude = gpd.read_file(FUDE_SRC)
    print(f"  n={len(fude)}, CRS={fude.crs}, "
          f"land_type counts: {fude.land_type.value_counts().to_dict()}")

    print(f"Reading H28: {H28_SRC}")
    h28 = gpd.read_file(H28_SRC)
    h28 = h28.to_crs(fude.crs)
    print(f"  n={len(h28)} (Ishigaki + Yonaguni)")

    # Project both to UTM 51N for area-correct intersection
    fude_utm = fude.to_crs(32651)
    h28_utm = h28.to_crs(32651)

    print("Computing per-fude majority H28 TIMOKU (this is O(n) but slow)...")
    maj = majority_h28_per_fude(fude_utm, h28_utm)

    fude_with = fude.merge(maj, on="polygon_uu", how="left")
    fude_with["h28_majority"] = fude_with["h28_majority"].fillna("NONE")
    fude_with["h28_cover_pct"] = fude_with["h28_cover_pct"].fillna(0.0)
    fude_with["h28_cane_cover_pct"] = fude_with["h28_cane_cover_pct"].fillna(0.0)

    print()
    print("H28 majority class distribution across fude polygons:")
    print(fude_with["h28_majority"].value_counts().head(15))

    out_all = OUT_DIR / "fude_with_h28.shp"
    fude_with.to_file(out_all)
    print(f"\n  → {out_all}  ({len(fude_with)} polygons)")

    cane = fude_with[fude_with["h28_majority"] == "サトウキビ畑"].copy()
    out_cane = OUT_DIR / "fude_with_h28_sugarcane.shp"
    cane.to_file(out_cane)
    print(f"  → {out_cane}  ({len(cane)} cane-majority fude polygons)")

    # Cluster-50 selection — same 5×5 km cell as the H28 calibration cluster
    cane_utm = cane.to_crs(32651)
    cane_utm["area_m2"] = cane_utm.geometry.area
    elig = cane_utm[
        (cane_utm["area_m2"] >= CLUSTER_MIN_AREA_M2) &
        (cane_utm["h28_cane_cover_pct"] >= CLUSTER_MIN_CANE_COVER * 100)
    ].reset_index(drop=True)
    cx = elig.geometry.centroid.x
    cy = elig.geometry.centroid.y
    in_cell = (((cx // GRID_CELL_M).astype(int) == CLUSTER_GX) &
               ((cy // GRID_CELL_M).astype(int) == CLUSTER_GY))
    pool = elig[in_cell].reset_index(drop=True)
    print(f"\nCluster pool (cell {CLUSTER_GX},{CLUSTER_GY}, "
          f"area ≥ {CLUSTER_MIN_AREA_M2} m², cane cover ≥ "
          f"{int(CLUSTER_MIN_CANE_COVER*100)}%): {len(pool)}")
    n = min(CLUSTER_N, len(pool))
    sample = pool.sample(n=n, random_state=CLUSTER_SEED).reset_index(drop=True)
    sample["sc_id"] = [f"sf_{i:04d}" for i in range(len(sample))]
    sample = sample.drop(columns=["area_m2"], errors="ignore")
    sample.to_crs(4326).to_file(OUT_DIR / "fude_h28_cane_cluster50.shp")
    print(f"  → {OUT_DIR / 'fude_h28_cane_cluster50.shp'}  (n={len(sample)})")


if __name__ == "__main__":
    main()
